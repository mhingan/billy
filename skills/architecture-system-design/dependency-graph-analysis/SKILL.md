---
name: dependency-graph-analysis
description: Extract and analyse module or package dependency graphs to find cycles, layering violations, high fan-in or fan-out hubs and unstable cores, then plan targeted decoupling. Use when untangling imports, enforcing architecture layers or assessing a refactor.
license: MIT
metadata:
  title: Dependency Graph Analysis
  version: "0.1.0"
  status: experimental
  tags: architecture, dependencies, cycles, layering, coupling, static-analysis
  tested-with: claude-code
---

# Dependency Graph Analysis

## Purpose

Coupling problems show up as symptoms - circular import errors, a "utils" package everything depends on, a domain layer that cannot be tested without a database, builds that recompile half the repo for a one-line change. The cause is visible only in the dependency graph. This Skill extracts that graph from source (not from diagrams or intent), measures it, names the specific edges that create cycles or cross forbidden layers, and proposes the smallest set of edge changes that fixes them, with a rule that stops regression.

## When to use

- Circular import errors, import-order-dependent behaviour, or modules that cannot be loaded in isolation.
- Defining or enforcing layers (e.g. `api -> application -> domain`, `domain` must not import `infrastructure`).
- Assessing blast radius before a refactor, extraction of a package or service, or deletion of a module.
- A code review where a new import crosses a boundary and you need evidence of whether it is a violation.

Do not use for: deciding where module or service boundaries should be from a domain perspective (`bounded-context-design`, `modular-monolith-design`, `microservices-boundary-design`); third-party dependency upgrades or vulnerabilities (`dependency-upgrade-strategy`, `dependency-supply-chain-security`); workspace/package ownership rules in a monorepo (`monorepo-boundary-management`); generic continuous architecture checks beyond dependencies (`architecture-fitness-functions`).

## Scope and boundaries

In scope: static import/require/use graphs at module and package granularity, build-target graphs (Bazel, Gradle, Nx, Cargo workspaces) when available, cycle detection, layer and forbidden-edge rules, coupling metrics, decoupling plans, regression gates.
Out of scope: runtime call graphs and service-to-service traffic (use tracing), performance of the build system itself, rewriting large parts of the codebase without a plan agreed by owners.

## Preconditions

Inspect before proposing anything:

1. Language(s) and the unit you will graph: Python modules, Java/Kotlin packages, TypeScript files or workspace packages, Go packages, Rust crates, build targets. Choose the coarsest unit that answers the question; file-level graphs of large repos are unreadable.
2. Source roots and what to exclude: generated code, vendored code, tests (graph tests separately - tests importing production code is expected).
3. Existing tooling and rules already in the repo, e.g. import-linter contracts (Python), ArchUnit tests (JVM), dependency-cruiser or ESLint boundary rules (JS/TS), `go list -deps`, `cargo tree`, Bazel `visibility`. Reuse before adding.
4. The intended architecture, if documented (ADR, README, layer diagram). If none exists, infer candidate layers from directory names and confirm with the user before enforcing them.
5. Dynamic loading: plugin registries, `importlib`, reflection, DI containers, string-based routing. Static graphs miss these edges; list them.

## Workflow

1. **Extract the graph** with the repo's ecosystem tool, or for Python run the bundled read-only helper:
   `python3 scripts/import_graph.py src --metrics`
   It parses files with `ast` (never imports them), resolves absolute and relative imports to internal modules, and ignores stdlib and third-party imports. Other ecosystems: e.g. `dependency-cruiser` (JS/TS), `jdeps` (JVM bytecode), `go list -f '{{.ImportPath}} {{.Imports}}' ./...`, `cargo tree`, `bazel query 'deps(//pkg/...)'`. Tool names are examples.
2. **Aggregate** to the unit from preconditions (collapse `app.orders.models.*` into `app.orders`) so the graph has tens, not thousands, of nodes. Report both levels when a package-level cycle is caused by a few file-level edges.
3. **Find cycles** as strongly connected components (Tarjan or Kosaraju). One SCC can contain many elementary cycles; report the SCC and the specific edges inside it, ranked by how many cycles each edge participates in or by how cheap it is to cut. The helper prints each SCC.
4. **Check layer rules**. Express the intended architecture as ordered layers or forbidden edges and test them:
   `python3 scripts/import_graph.py src --layers app.api,app.application,app.domain,app.infrastructure`
   `python3 scripts/import_graph.py src --forbid app.domain=app.infrastructure --forbid app.billing=app.shipping`
   Example output (exit status 1 when anything is found):
   ```
   212 module(s), 948 internal import edge(s)
   cycle (3): app.billing.invoice <-> app.orders.models <-> app.orders.pricing
   layer violation: app.domain.orders imports app.infrastructure.db (app.domain -> app.infrastructure forbidden)
   1 cycle(s), 1 violation(s). Static analysis only: dynamic imports (importlib, __import__, plugins) are not seen.
   ```
   Layers are top to bottom; a module may import its own layer and lower ones only. Note: dependency-inversion designs often put `infrastructure` above `domain` (infrastructure implements domain ports); encode the design actually intended.
5. **Measure coupling** per unit: fan-in (afferent, Ca), fan-out (efferent, Ce), instability I = Ce / (Ca + Ce). Interpret with [references/coupling-metrics.md](references/coupling-metrics.md): a module with high Ca should be stable (low I) and ideally abstract; high Ca with high Ce is a hub that transmits change everywhere.
6. **Diagnose each finding** before proposing a fix: why does the edge exist? Common causes are a type used only for annotations, a shared constant or DTO living in the wrong module, a callback that should be an interface/port, two modules that are really one, or a "common" module that accreted domain logic.
7. **Choose the decoupling move** from the decision table and apply it to the minimum set of edges that breaks the SCC or removes the violation. Prefer moves that reduce Ce of high-Ca modules.
8. **Add a regression gate**: commit the rules in the ecosystem's enforcement tool (import-linter contract, ArchUnit test, dependency-cruiser rule) or run the helper in CI with the same `--layers`/`--forbid` arguments. For Python, an import-linter contract in `.importlinter` or `setup.cfg` looks like this (INI form; `pyproject.toml` uses `[tool.importlinter]` tables instead):
   ```ini
   [importlinter]
   root_package = app

   [importlinter:contract:layers]
   name = Layered architecture
   type = layers
   layers =
       app.api
       app.application
       app.domain
   ```
   For legacy violations, baseline them explicitly with an owner and a removal plan rather than loosening the rule.
9. **Verify** as below and report.

## Decision criteria

| Finding | Preferred move | Avoid |
|---|---|---|
| Cycle caused only by type annotations (Python) | Import under `if TYPE_CHECKING:` with postponed annotations, or move the shared type to a lower module | Function-level imports scattered as a workaround |
| Cycle via a shared data type or constant | Extract the type into a lower, dependency-free module both import | Duplicating the type |
| Lower layer needs to call upper layer | Dependency inversion: define an interface/port in the lower layer, implement above, inject | Direct import "just this once" |
| Two modules in one SCC change together and share invariants | Merge them, then re-split along a real seam | Forcing an artificial interface between them |
| Event-style notification across modules | Publish an event or callback registry owned by the lower module | Upper module polling lower internals |
| `utils`/`common` with high Ca and high Ce | Split by concern; move domain logic back to its owner; keep the remainder dependency-free | Adding more to it |
| High Ca module that changes often | Stabilise its interface; move volatile parts out | Letting every consumer depend on internals |
| Lazy import inside a function to dodge a cycle | Treat as a cycle still present; fix structurally or document why it is acceptable | Counting it as resolved |

Trade-off to state explicitly: each inversion or extraction adds an indirection; justify it by the cycle or violation it removes, not by aesthetics.

## Safety requirements

- Analysis is read-only. Moving modules, renaming packages or changing public import paths changes APIs for other repositories and plugins; get owner approval and plan re-exports or deprecation shims.
- Do not import or execute the analysed code to discover dependencies; untrusted or side-effectful module top-levels can run arbitrary code. The bundled helper parses only.
- Do not disable or loosen existing architecture tests to land a change; add an explicit, owned baseline entry instead and flag it for review.
- Mass automated refactors (codemods across the repo) need human approval and must be split into reviewable steps.

## Verification

1. Re-run the graph extraction after changes: the targeted SCC is gone or smaller, and `--layers`/`--forbid` checks return exit status 0 (or only baselined entries).
2. Show before/after numbers for the affected units: SCC sizes, Ca, Ce, I.
3. Each module touched still imports in isolation, e.g. `python3 -c "import app.orders"` in a clean interpreter, or the ecosystem equivalent (`go build ./...`, `tsc --noEmit`).
4. Full test suite passes; no new function-level imports were introduced to hide cycles (grep the diff for indented `import`).
5. The CI gate fails on a deliberately introduced forbidden import (show it once, then revert).
6. When the helper is used, cross-check one reported cycle by reading the import lines it names; static resolution can miss `importlib` calls and namespace-package edge cases.

If tooling cannot run (missing language toolchain, very large repo), state which numbers are missing and how to produce them.

## Expected output

1. Graph summary: unit of analysis, node and edge counts, exclusions, dynamic edges not captured.
2. Cycles: each SCC with its members and the specific edges recommended for cutting.
3. Layer violations: source module, imported module, rule broken.
4. Coupling table for the top hubs (Ca, Ce, I) with interpretation.
5. Decoupling plan: ordered moves, each with the edges it removes and the risk to public import paths.
6. Enforcement: rule file or CI command, plus any baseline with owners.
7. Verification evidence gathered and checks still outstanding.

## Failure conditions

Stop and ask instead of guessing when:

- The intended layering is undocumented and the directory structure supports more than one interpretation.
- A large share of edges is dynamic (plugin systems, DI by string name) so the static graph would mislead.
- Fixing a cycle requires changing a public import path consumed outside the repository and owners are unknown.
- The graph is too large to reason about at the chosen granularity and no aggregation boundary is evident.
