#!/usr/bin/env python3
"""Build a static Python import graph for a source root and report cycles and layer violations.

Read-only: parses files with the stdlib `ast` module; never imports or executes them.
Only imports that resolve to modules under ROOT are graphed (third-party and stdlib are ignored).

Usage:
  python3 import_graph.py ROOT [--forbid SRC=DST ...] [--layers TOP,MID,BOTTOM]
                               [--exclude-type-checking] [--metrics]

  ROOT        directory that contains the top-level package(s), e.g. `src`
  --forbid    modules under prefix SRC must not import modules under prefix DST
              (prefix match on dotted names: `app.domain` matches `app.domain.orders`)
  --layers    ordered top to bottom; a layer may import itself and layers below it only
  --exclude-type-checking   ignore imports inside `if TYPE_CHECKING:` blocks
  --metrics   print fan-in (Ca), fan-out (Ce) and instability I = Ce / (Ca + Ce) per module

Exit status: 0 no findings, 1 cycles or violations found, 2 usage error.
"""
import argparse
import ast
import os
import sys


def module_name(root, path):
    rel = os.path.relpath(path, root)
    parts = rel[:-3].split(os.sep)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def discover(root):
    """Return {module_name: file_path} for every .py file under root."""
    found = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "__pycache__")
        for name in sorted(filenames):
            if name.endswith(".py"):
                path = os.path.join(dirpath, name)
                mod = module_name(root, path)
                if mod:
                    found[mod] = path
    return found


def _is_type_checking(test):
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING")


def _iter_imports(tree, exclude_type_checking):
    stack = [tree]
    while stack:
        node = stack.pop()
        if exclude_type_checking and isinstance(node, ast.If) and _is_type_checking(node.test):
            stack.extend(node.orelse)
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        stack.extend(ast.iter_child_nodes(node))


def _resolve(name, modules):
    """Longest dotted prefix of name that is a known module, or None."""
    parts = name.split(".")
    while parts:
        candidate = ".".join(parts)
        if candidate in modules:
            return candidate
        parts.pop()
    return None


def imports_of(source, mod, is_package, modules, exclude_type_checking=False):
    """Return the set of internal modules imported by `mod` given its source text."""
    tree = ast.parse(source)
    targets = set()
    for node in _iter_imports(tree, exclude_type_checking):
        if isinstance(node, ast.Import):
            for alias in node.names:
                hit = _resolve(alias.name, modules)
                if hit:
                    targets.add(hit)
            continue
        if node.level:
            base = mod.split(".") if is_package else mod.split(".")[:-1]
            if node.level > 1:
                base = base[: len(base) - (node.level - 1)]
            prefix = ".".join(base + ([node.module] if node.module else []))
        else:
            prefix = node.module or ""
        for alias in node.names:
            full = f"{prefix}.{alias.name}" if prefix else alias.name
            hit = full if full in modules else _resolve(prefix, modules) if prefix else None
            if hit:
                targets.add(hit)
    return targets


def build_graph(root, exclude_type_checking=False):
    """Return (graph, errors): graph is {module: set(imported internal modules)}."""
    modules = discover(root)
    graph, errors = {}, []
    for mod, path in modules.items():
        try:
            with open(path, encoding="utf-8") as fh:
                source = fh.read()
            is_pkg = os.path.basename(path) == "__init__.py"
            graph[mod] = imports_of(source, mod, is_pkg, modules, exclude_type_checking)
        except (SyntaxError, UnicodeDecodeError) as exc:
            errors.append(f"{path}: could not parse ({exc.__class__.__name__})")
            graph[mod] = set()
    return graph, errors


def tarjan_scc(graph):
    """Iterative Tarjan strongly connected components. Returns list of sorted lists."""
    index, low, on_stack = {}, {}, set()
    stack, result, counter = [], [], [0]
    for start in sorted(graph):
        if start in index:
            continue
        work = [(start, iter(sorted(graph.get(start, ()))))]
        index[start] = low[start] = counter[0]
        counter[0] += 1
        stack.append(start)
        on_stack.add(start)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter[0]
                    counter[0] += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(sorted(graph.get(child, ())))))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    item = stack.pop()
                    on_stack.discard(item)
                    comp.append(item)
                    if item == node:
                        break
                result.append(sorted(comp))
    return result


def find_cycles(graph):
    """SCCs of size > 1 plus self-imports, sorted for deterministic output."""
    cycles = [c for c in tarjan_scc(graph) if len(c) > 1 or c[0] in graph.get(c[0], ())]
    return sorted(cycles, key=lambda c: (-len(c), c))


def _under(mod, prefix):
    return mod == prefix or mod.startswith(prefix + ".")


def check_forbidden(graph, rules):
    """rules: list of (src_prefix, dst_prefix). Returns sorted (src, dst, rule) violations."""
    out = []
    for src, targets in graph.items():
        for dst in targets:
            for a, b in rules:
                if _under(src, a) and _under(dst, b) and not _under(dst, a):
                    out.append((src, dst, f"{a} -> {b} forbidden"))
    return sorted(set(out))


def layer_rules(layers):
    """Ordered top-to-bottom layers -> forbidden (lower, higher) pairs."""
    return [(layers[i], layers[j]) for i in range(len(layers)) for j in range(i)]


def metrics(graph):
    """Return {module: (fan_in, fan_out, instability)}; instability is None for isolated modules."""
    fan_in = {m: 0 for m in graph}
    for src, targets in graph.items():
        for dst in targets:
            if dst != src:
                fan_in[dst] = fan_in.get(dst, 0) + 1
    out = {}
    for m in graph:
        ce = len(graph[m] - {m})
        ca = fan_in.get(m, 0)
        out[m] = (ca, ce, round(ce / (ca + ce), 2) if ca + ce else None)
    return out


def parse_rule(text):
    if "=" not in text:
        raise argparse.ArgumentTypeError(f"rule must be SRC=DST, got {text!r}")
    a, b = (p.strip() for p in text.split("=", 1))
    if not a or not b:
        raise argparse.ArgumentTypeError(f"rule must be SRC=DST, got {text!r}")
    return a, b


def main(argv):
    ap = argparse.ArgumentParser(description="Static Python import graph: cycles and layer violations.")
    ap.add_argument("root")
    ap.add_argument("--forbid", action="append", type=parse_rule, default=[], metavar="SRC=DST")
    ap.add_argument("--layers", default="")
    ap.add_argument("--exclude-type-checking", action="store_true")
    ap.add_argument("--metrics", action="store_true")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.root):
        print(f"not a directory: {args.root}")
        return 2

    graph, errors = build_graph(args.root, args.exclude_type_checking)
    for err in errors:
        print(f"warning: {err}")
    rules = list(args.forbid)
    if args.layers:
        rules += layer_rules([x.strip() for x in args.layers.split(",") if x.strip()])

    cycles = find_cycles(graph)
    violations = check_forbidden(graph, rules)
    edges = sum(len(t) for t in graph.values())
    print(f"{len(graph)} module(s), {edges} internal import edge(s)")
    for comp in cycles:
        print(f"cycle ({len(comp)}): " + " <-> ".join(comp))
    for src, dst, rule in violations:
        print(f"layer violation: {src} imports {dst} ({rule})")
    if args.metrics:
        print("module\tCa\tCe\tI")
        for m, (ca, ce, inst) in sorted(metrics(graph).items()):
            print(f"{m}\t{ca}\t{ce}\t{'-' if inst is None else inst}")
    total = len(cycles) + len(violations)
    print(f"{len(cycles)} cycle(s), {len(violations)} violation(s). Static analysis only: "
          "dynamic imports (importlib, __import__, plugins) are not seen.")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
