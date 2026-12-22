# Property patterns and stateful testing

Library docs: Hypothesis https://hypothesis.readthedocs.io, fast-check https://fast-check.dev. API names below are stable in recent releases; confirm against the version pinned in the project.

## Discovering properties: questions to ask

1. Is there an inverse? -> round-trip.
2. What must always be true of the output, or of the system after the call? -> invariant.
3. Is there a simpler, slower, or older implementation? -> oracle.
4. If I change the input in a known way, how must the output change? -> metamorphic.
5. Does doing it twice equal doing it once? -> idempotence.
6. Does order matter? Should it? -> commutativity.
7. What did the last three bug reports have in common? -> generator emphasis.

## Generators

Hypothesis, constructive generation of a valid date range:

```python
from datetime import timedelta
from hypothesis import strategies as st

@st.composite
def date_ranges(draw):
    start = draw(st.dates())
    length = draw(st.integers(min_value=0, max_value=366))
    return start, start + timedelta(days=length)
```

Note: `st.dates()` can produce dates near `date.max`; the addition above can overflow. Either bound `st.dates(max_value=...)` or treat overflow as part of the domain. Generators encode domain decisions; write them down.

fast-check equivalent with `chain` so shrinking still works:

```ts
const dateRange = fc
  .date({ min: new Date("1970-01-01"), max: new Date("2100-01-01") })
  .chain((start) =>
    fc.integer({ min: 0, max: 366 }).map((d) => [start, new Date(start.getTime() + d * 86_400_000)] as const),
  );
```

## Metamorphic examples

| System | Relation |
|---|---|
| Search | Results for `q AND f` are a subset of results for `q` |
| Pricing | Doubling quantity never decreases total; total is sum of line totals |
| Image resize | Resizing to the same size is identity (within tolerance) |
| Compiler/optimizer | Optimised and unoptimised programs produce the same output |
| ML scoring | Adding an irrelevant feature does not change the ranking beyond tolerance |

## Stateful / model-based tests

Hypothesis `RuleBasedStateMachine`:

```python
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

class CacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.real = LRUCache(capacity=3)
        self.model = {}      # plus an explicit recency list in a full model
        self.order = []

    @rule(k=st.integers(0, 5), v=st.integers())
    def put(self, k, v):
        self.real.put(k, v)
        self.model[k] = v
        self.order = [x for x in self.order if x != k] + [k]
        if len(self.order) > 3:
            self.model.pop(self.order.pop(0))

    @precondition(lambda self: self.model)
    @rule(data=st.data())
    def get_present(self, data):
        k = data.draw(st.sampled_from(sorted(self.model)))
        assert self.real.get(k) == self.model[k]
        self.order = [x for x in self.order if x != k] + [k]

    @invariant()
    def size_bounded(self):
        assert len(self.real) <= 3

TestCache = CacheMachine.TestCase
```

fast-check uses `fc.commands([...])` with command classes implementing `check(model)` and `run(model, real)`, executed by `fc.modelRun(setup, cmds)` (or `fc.asyncModelRun` for async systems). Failures shrink to a minimal command sequence.

Model rules:
- The model must be obviously correct; if it is not, it needs its own example tests.
- Every command checks a postcondition; invariants check global rules after each step.
- Preconditions express when a command is legal; do not let the real system throw and swallow the exception.

## Reproducing in CI

Hypothesis profiles, typically in `conftest.py`:

```python
from hypothesis import settings
settings.register_profile("ci", max_examples=200, deadline=None, print_blob=True)
settings.register_profile("nightly", max_examples=2000, deadline=None)
```

Select with `pytest --hypothesis-profile=ci`. `print_blob=True` makes failures print a `@reproduce_failure` blob usable across machines (only valid for the same Hypothesis version). `derandomize=True` makes runs deterministic; use it where flaky-looking discoveries would block unrelated PRs, and keep random exploration in a scheduled job.

fast-check: log the `seed` printed on failure; global settings via `fc.configureGlobal({ numRuns, seed })` in the test setup file, driven by an environment variable so CI can replay a reported seed.
