# Async and message contracts

Asynchronous interfaces invert the HTTP roles: the *producer* (publisher) is the provider of the contract, the *consumer* (subscriber) defines what it needs. No broker, queue or network is involved in the tests themselves.

## Consumer test

- Build an expected message with matchers (type, regex, each-like) and metadata the handler uses (content type, event type header, schema version).
- Pass the message to the **real handler function** (the code that deserializes and acts), with its side-effecting dependencies faked.
- The tool records the message expectation into the contract.

## Producer verification

- For each expected message description, call the **real code that builds the message** (the serializer or domain-event mapper), not a fixture.
- The verifier compares the produced payload and metadata against the contract.
- Provider states are rare but legitimate ("an order with two lines was placed").

Pact supports this as message pacts (specification V3) and asynchronous/synchronous message interactions (specification V4); confirm what the language library in use implements.

## Schema registry alternative

For Avro, protobuf or JSON Schema topics with a registry:

| Compatibility mode | Guarantees | Deploy order |
|---|---|---|
| Backward | New schema can read data written with the previous schema | Upgrade consumers first |
| Forward | Previous schema can read data written with the new schema | Upgrade producers first |
| Full | Both | Any order |
| Transitive variants | Checked against all previous versions, not only the last | Needed when old messages are replayed |

Registry checks prove structural compatibility only. Add consumer-driven message contracts when consumers depend on semantics a schema cannot express (an enum value that must appear, a field that is optional in the schema but always required by the consumer).

## Specifics to contract

- Event type / discriminator and schema version fields.
- Ordering key or partition key format if consumers rely on it.
- Idempotency key presence; consumers must handle redelivery, so include it in the contract.
- Do not contract broker-level behaviour (retention, delivery guarantees); that is infrastructure configuration, tested elsewhere.
