# Test plan template

## Scope

- Change: <PR / feature / release>, base `<sha>`, head `<sha>`
- Evidence used: diff, git history of touched paths, issue labels, postmortems, existing tests
- Evidence missing: <e.g. no production usage data; likelihood scores are structural only>

## Risk register

| ID | Failure statement | L | Evidence | I | Reason | P | Override |
|---|---|---|---|---|---|---|---|
| R1 | Refund above original charge is accepted | 2 | `refunds.py` changed, 2 past fixes | 3 | Money leaves the business, silent | 6 | |
| R2 | Tenant A can read tenant B invoice via export endpoint | 1 | New endpoint, reuses policy | 3 | Privacy breach, irreversible | 3 | High: silent and irreversible |

## Mapping

| Risk | Level | Technique | Test | Status |
|---|---|---|---|---|
| R1 | Unit | Boundary examples + property (refund <= captured) | `test_refund_limits` | to write |
| R2 | Integration | Cross-tenant request through real middleware | `test_export_tenant_isolation` | to write |

## Not tested and why

| Risk | Reason | Compensating control | Accepted by |
|---|---|---|---|
| R7 | Provider sandbox cannot simulate chargeback race | Daily reconciliation job alert | <name, date> |

## Exit criteria

- All "to write" tests for high risks merged and passing on the release commit.
- Fault injection performed for R1, R2 with the test failing as expected.
- Reconciliation alert for R7 deployed before rollout.

## Verification log

- `<command>` -> <result>
- Outstanding: <items>
