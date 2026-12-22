# Breaking-change rules

Classify every contract modification. Tools such as oasdiff (OpenAPI) and `buf breaking` (protobuf) automate much of this, but their rule sets differ by version and configuration; treat this table as the reasoning behind the gate, not a replacement for it.

## HTTP / OpenAPI

| Change | Request side | Response side |
|---|---|---|
| Add optional field | Safe | Safe if clients ignore unknown fields (state this as a documented client rule) |
| Add required field | Breaking | Safe |
| Remove field | Safe if server ignores it; breaking if clients rely on it being honoured | Breaking |
| Make optional field required | Breaking | Safe |
| Make required field optional | Safe | Breaking (clients may dereference it) |
| Narrow type/format/pattern, lower `maxLength`, add `minimum` | Breaking | Safe |
| Widen type/constraints | Safe | Breaking (clients may validate strictly) |
| Add enum value | Safe | Breaking for clients with exhaustive switches unless enums were documented as open |
| Remove enum value | Breaking | Safe |
| Rename field, path, parameter, `operationId` | Breaking | Breaking (`operationId` rename breaks generated clients) |
| Remove operation or path | Breaking | - |
| Add new required query/header parameter | Breaking | - |
| Change status code for an existing outcome | - | Breaking |
| Add a new error status | - | Usually safe if clients handle unknown 4xx/5xx generically; document |
| Change default value | Behaviourally breaking | Behaviourally breaking |
| Change pagination style or sort order default | Breaking | Breaking |
| Change security requirement (add auth) | Breaking | - |

## protobuf / gRPC

| Change | Classification |
|---|---|
| Add field with new tag | Safe |
| Remove field without `reserved` tag and name | Breaking risk (future reuse corrupts data) |
| Change field tag number | Breaking (wire) |
| Change field type | Breaking unless wire-compatible and semantically equal; do not rely on it |
| Rename field | Wire-safe, breaks JSON mapping and generated code |
| Move field into or out of a `oneof` | Breaking |
| Remove or rename RPC, service or package | Breaking |
| Change `optional`/`repeated` cardinality | Breaking |
| Add enum value | Wire-safe; consumers on older schemas see unknown value; ensure a `*_UNSPECIFIED = 0` exists |

## AsyncAPI / events

Producers and consumers deploy independently and old messages may be replayed from retention. Additive optional fields only; never repurpose a field; a semantic change is a new message type or a new channel. If a schema registry is in use, configure its compatibility mode (backward, forward or full) to match who upgrades first.

## When a break is unavoidable

1. Try an additive alternative first (new field next to old, new operation, new enum with old kept).
2. Otherwise route to `api-versioning-strategy` for versioning, deprecation headers and sunset timeline.
3. Never ship a break hidden behind a lint suppression.
