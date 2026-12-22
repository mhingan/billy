# Threat model worksheet

Copy this file next to the design it describes and fill every section. Delete the guidance lines in italics once filled.

## 1. Scope

- System / feature:
- Version, commit or design doc reference:
- In scope:
- Out of scope:
- Model author(s):
- Reviewer(s):
- Date:
- Next review trigger or date:

## 2. Assumptions

*Each assumption that turns out false is a threat. Number them.*

| ID | Assumption | If false, which threat rows change |
|---|---|---|
| A1 | | |

## 3. Assets

| ID | Asset | Classification | Why an attacker wants it |
|---|---|---|---|
| AS1 | | | |

## 4. Actors

| ID | Actor | Trust level | Legitimate capabilities |
|---|---|---|---|
| AC1 | | | |

## 5. Data flow diagram

*Mermaid or text. Number elements: E (external entity), P (process), D (data store), F (data flow). Draw trust boundaries as subgraphs.*

```mermaid
flowchart LR
  subgraph Internet
    E1[User browser]
  end
  subgraph Edge
    P1[API gateway]
  end
  subgraph Internal
    P2[Service]
    D1[(Database)]
  end
  E1 -- "F1 HTTPS, session cookie, personal data" --> P1
  P1 -- "F2 HTTP, internal JWT" --> P2
  P2 -- "F3 TLS, DB role app_user" --> D1
```

## 6. Trust boundaries

| ID | Boundary | Flows crossing it |
|---|---|---|
| TB1 | | |

## 7. Threats

*One row per threat. Category: S, T, R, I, D or E. Rating from the likelihood x impact grid in SKILL.md. Treatment: mitigate, eliminate, transfer, accept.*

| ID | Element | Cat | Threat (actor, action, element, consequence) | Likelihood | Impact | Rating | Rationale | Treatment | Control | Verification | Owner | Work item | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | | | | | | | | | | | | | open |

## 8. Accepted risks

| Threat ID | Reason | Compensating control | Accepted by (name) | Review date | Confirmed (yes / pending) |
|---|---|---|---|---|---|
| | | | | | pending |

## 9. Summary

- Critical:
- High:
- Unverified controls:
- Open work items:
