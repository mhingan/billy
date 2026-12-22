# Personal data inventory

Engineering inventory to support, not replace, the controller's records of processing. Columns marked (owner) are filled by the privacy or legal owner, never inferred by an engineer or agent.

- System:
- Inventory owner:
- Privacy owner (DPO or equivalent):
- Last reviewed:

## Stores

| Store | Field group | Data category | Special category (Art. 9) | Subject type | Identifier keys | Purpose (owner) | Lawful basis (owner) | Source | Retention period (owner) | Clock start | Deletion mechanism | Processors receiving it | Engineering owner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e.g. postgres `users` | email, name | contact | no | customer | user_id, email | | | signup form | | account closure | erasure job `erase_user` | email provider | |

## Processors

| Processor | Data sent | Purpose (owner) | Deletion API or method | Their retention / backup period | DPA in place (owner) |
|---|---|---|---|---|---|
| | | | | | |

## Gaps

| Gap | Store or flow | Decision or work needed | Owner | Due |
|---|---|---|---|---|
| | | | | |
