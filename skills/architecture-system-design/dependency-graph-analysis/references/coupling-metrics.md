# Coupling metrics

Metrics after Robert C. Martin's package principles. They are heuristics for where to look, not targets to optimise.

| Metric | Definition | Read as |
|---|---|---|
| Ca (afferent coupling, fan-in) | Number of other units that depend on this unit | How many things break if this changes |
| Ce (efferent coupling, fan-out) | Number of other units this unit depends on | How many reasons this unit has to change |
| I (instability) | Ce / (Ca + Ce), 0..1; undefined if isolated | 0 = maximally stable (depended upon, depends on nothing), 1 = maximally unstable |
| A (abstractness) | Abstract types / total types in the unit | Only meaningful in languages with interfaces/abstract classes |
| D (distance from main sequence) | abs(A + I - 1) | Near 0 is balanced; high values flag the two zones below |

Counting choices to state in any report: whether Ca/Ce count units or edges, whether test code is included, and the aggregation level. Results are only comparable when these match.

## Patterns

| Pattern | Signature | Risk | Typical move |
|---|---|---|---|
| Stable core | High Ca, low Ce, low I | Fine if its interface rarely changes | Keep dependencies out; review changes carefully |
| Zone of pain | Low I, low A, high Ca (concrete and depended upon) | Every change ripples; hard to evolve | Extract interfaces, move volatile logic out |
| Hub | High Ca and high Ce | Transmits change from many dependencies to many dependants | Split by concern |
| Leaf / entry point | Ca near 0, high Ce, I near 1 | Normal for CLIs, API handlers, composition roots | None |
| Zone of uselessness | High A, Ca near 0 | Abstractions nobody uses | Delete or inline |
| Stable Dependencies Principle violation | A unit depends on a unit with higher I than itself | Stable code pinned to volatile code | Invert the dependency or stabilise the target |

## Cycle reporting

- A strongly connected component (SCC) with n members means every member is reachable from every other; changing any one may require rebuilding or retesting all n.
- Report SCC size and the minimal edges to cut. Finding a true minimum feedback edge set is NP-hard in general; for small SCCs reason by hand, prioritising edges that are (a) annotation-only, (b) from a lower to a higher layer, (c) to a single shared type.
- Self-loops (a module importing itself) are almost always mistakes or circular package `__init__` re-exports.

## Python specifics

- `from pkg import name` may be a submodule or an attribute of `pkg/__init__.py`; static tools must check both. Re-exports in `__init__.py` create edges from the package to its submodules, which frequently form cycles with submodules that import the package.
- `if TYPE_CHECKING:` imports do not execute at runtime but still express design coupling; analyse with and without them (`--exclude-type-checking`).
- Imports inside functions still form dependencies; they only defer the failure.
