# Incremental replacement patterns

Background: Martin Fowler's articles on Strangler Fig Application and Branch By Abstraction (https://martinfowler.com/bliki/StranglerFigApplication.html, https://martinfowler.com/bliki/BranchByAbstraction.html) and the refactoring catalog (https://refactoring.com/catalog/).

## Branch by abstraction (inside one codebase)

1. Introduce an abstraction (interface, protocol, function type) matching how callers use the old component. Old implementation implements it. Commit: structure only.
2. Move callers to the abstraction, one group per commit. Behaviour unchanged.
3. Build the new implementation behind the abstraction, tested against the same characterization tests (run the suite against both implementations).
4. Switch: per caller, per configuration, or behind a feature flag with a default of old. This is a behaviour-relevant change: own commit, own review, monitored rollout.
5. Remove the old implementation and, if no longer useful, the abstraction and the flag.

Keeps trunk releasable at every step; no long-lived branch.

## Strangler fig (across a boundary)

1. Find or create a seam where requests can be routed: HTTP router, API gateway, facade, message router, CLI dispatcher.
2. Route one narrow slice (endpoint, tenant, message type) to the new component; everything else stays on the old.
3. Compare: logs, metrics, error rates; for read paths, shadow traffic with response comparison before switching.
4. Grow the slice; retire the old code for each slice once no traffic reaches it (verify with access logs or metrics).
5. Data ownership is the hard part: decide which side owns writes per slice; avoid both sides writing the same data without a synchronisation plan (see `database-schema-evolution` for schema-side sequencing).

## Parallel run / shadow comparison

- Run old and new on the same input; serve the old result; log differences with enough context to reproduce.
- Exclude side effects from the new path (no writes, no messages) or redirect them to a sandbox.
- Define the switch criterion up front (for example: zero unexplained differences over an agreed volume and period).
- Remove the comparison harness after switching; it costs latency and money.

## Expand / migrate / contract for internal APIs

1. Add the new function/signature alongside the old one; old delegates to new (or vice versa).
2. Migrate callers mechanically (codemod), in batches.
3. Mark old as deprecated with a linter rule preventing new uses.
4. Remove the old one when no callers remain.

## Choosing

| Constraint | Pattern |
|---|---|
| Single codebase, component used in many places | Branch by abstraction |
| Separable entry points, separate deployable possible | Strangler fig |
| Correctness-critical computation, deterministic inputs | Parallel run |
| Signature change with many call sites | Expand / migrate / contract plus codemod |
