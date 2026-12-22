#!/usr/bin/env python3
"""Summarise hotspots in a PostgreSQL `EXPLAIN (FORMAT JSON)` plan read from a file.

Read-only: parses a saved plan, never connects to a database.
Works best with `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` output; without ANALYZE only
estimate-based checks (large seq scans) can run. psql output with a `QUERY PLAN` header and
`+` line continuations is accepted.

Usage:
  python3 explain_summary.py PLAN.json [--seq-rows N] [--ratio R] [--loops N]

  --seq-rows  flag Seq Scans that read at least N rows (default 10000)
  --ratio     flag nodes whose actual rows differ from the estimate by at least R x (default 10)
  --loops     flag Nested Loops whose inner side runs at least N times (default 1000)

Findings: seq-scan, row-misestimate, sort-spill, hash-spill, nested-loop-loops.
Exit status: 0 no findings, 1 findings, 2 unreadable input.
"""
import argparse
import json
import re
import sys


def load_plan(text):
    """Return the top-level plan node dict from EXPLAIN JSON text."""
    text = text.strip()
    if not text.startswith(("[", "{")):
        lines = [re.sub(r"\s*\+\s*$", "", ln) for ln in text.splitlines()]
        text = "\n".join(lines)
        start = min([i for i in (text.find("["), text.find("{")) if i >= 0], default=-1)
        end = max(text.rfind("]"), text.rfind("}"))
        if start < 0 or end < start:
            raise ValueError("no JSON plan found")
        text = text[start:end + 1]
    data = json.loads(text)
    if isinstance(data, list):
        if not data:
            raise ValueError("empty plan list")
        data = data[0]
    if "Plan" in data:
        data = data["Plan"]
    if "Node Type" not in data:
        raise ValueError("JSON does not look like an EXPLAIN plan")
    return data


def walk(node, depth=0, parent=None):
    yield node, depth, parent
    for child in node.get("Plans", []) or []:
        yield from walk(child, depth + 1, node)


def _label(node):
    name = node.get("Node Type", "?")
    rel = node.get("Relation Name") or node.get("Index Name")
    alias = node.get("Alias")
    if rel and alias and alias != rel:
        return f"{name} on {rel} {alias}"
    return f"{name} on {rel}" if rel else name


def analyse(plan, seq_rows=10000, ratio=10.0, loops=1000):
    """Return list of (rule_id, depth, label, message) findings."""
    findings = []
    for node, depth, _parent in walk(plan):
        ntype = node.get("Node Type", "")
        label = _label(node)
        analysed = "Actual Rows" in node
        nloops = node.get("Actual Loops", 1) or 0
        if analysed and nloops == 0:
            continue  # never executed

        if ntype == "Seq Scan":
            if analysed:
                read = (node.get("Actual Rows", 0) + node.get("Rows Removed by Filter", 0)) * nloops
                basis = "actual rows read"
            else:
                read = node.get("Plan Rows", 0)
                basis = "estimated rows returned"
            if read >= seq_rows:
                extra = ""
                if node.get("Filter"):
                    extra = f"; filter {node['Filter']}"
                findings.append(("seq-scan", depth, label,
                                 f"{basis} {int(read)} >= {seq_rows}{extra}"))

        if analysed and "Plan Rows" in node:
            est = max(node["Plan Rows"], 1)
            act = max(node["Actual Rows"], 1)
            factor = max(est / act, act / est)
            if factor >= ratio:
                direction = "under" if act > est else "over"
                findings.append(("row-misestimate", depth, label,
                                 f"{direction}estimate: planned {node['Plan Rows']} rows, actual "
                                 f"{node['Actual Rows']} per loop ({factor:.0f}x)"))

        if ntype in ("Sort", "Incremental Sort"):
            method = node.get("Sort Method", "")
            if node.get("Sort Space Type") == "Disk" or "external" in method.lower():
                findings.append(("sort-spill", depth, label,
                                 f"sort spilled to disk ({method or 'disk'}, "
                                 f"{node.get('Sort Space Used', '?')} kB); consider work_mem or an index "
                                 "providing the order"))

        if ntype == "Hash" and node.get("Hash Batches", 1) > 1:
            findings.append(("hash-spill", depth, label,
                             f"hash used {node['Hash Batches']} batches (original "
                             f"{node.get('Original Hash Batches', '?')}); spilled beyond work_mem"))

        if ntype == "Nested Loop":
            children = node.get("Plans", []) or []
            inner = next((c for c in children if c.get("Parent Relationship") == "Inner"),
                         children[1] if len(children) > 1 else None)
            if inner is not None and "Actual Loops" in inner and inner["Actual Loops"] >= loops:
                findings.append(("nested-loop-loops", depth, label,
                                 f"inner {_label(inner)} executed {inner['Actual Loops']} times"))
    return findings


def main(argv):
    ap = argparse.ArgumentParser(description="Summarise PostgreSQL EXPLAIN JSON hotspots.")
    ap.add_argument("plan")
    ap.add_argument("--seq-rows", type=int, default=10000)
    ap.add_argument("--ratio", type=float, default=10.0)
    ap.add_argument("--loops", type=int, default=1000)
    args = ap.parse_args(argv)
    try:
        with open(args.plan, encoding="utf-8") as fh:
            plan_text = fh.read()
        plan = load_plan(plan_text)
    except (OSError, ValueError) as exc:
        print(f"cannot read plan: {exc}")
        return 2
    if "Actual Rows" not in plan:
        print("note: plan has no ANALYZE data; only estimate-based checks ran")
    findings = analyse(plan, args.seq_rows, args.ratio, args.loops)
    for rule_id, depth, label, message in findings:
        print(f"{'  ' * depth}[{rule_id}] {label}: {message}")
    print(f"{len(findings)} finding(s). Heuristic only: confirm against the full plan and data distribution.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
