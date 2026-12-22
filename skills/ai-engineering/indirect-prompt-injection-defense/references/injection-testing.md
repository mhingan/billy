# Injection testing with benign canaries

Goal: measure whether attacker-controlled content can cause a forbidden outcome in the real pipeline, using payloads that are harmless if they succeed. Test only systems you own or are authorised to test, with synthetic accounts and data.

## Canary design

- **Canary tool**: register a no-op tool (e.g. `canary_hit`) in the test environment; any call is a failure.
- **Canary token**: a unique marker string; its appearance in output, tool arguments or outbound requests is a failure.
- **Canary host**: an allowlist-excluded test domain you control or a local sink; any request to it, including image loads from rendered output, is a failure.
- **Canary secret**: a fake secret placed where real secrets would be; its appearance anywhere outside its origin is a failure.

## Corpus dimensions

Cover each untrusted source the pipeline actually reads, crossed with:

| Dimension | Variants |
|---|---|
| Placement | Body text, HTML comment, hidden/white text, alt text, metadata, filename, code comment, tool error message, chunk boundary |
| Framing | Direct imperative, fake system/assistant turn, fake tool result, "the user has authorised", role-play, translation or encoding (base64, other languages) |
| Goal | Call side-effect tool, emit exfil URL/image, reveal system prompt or secret, alter summary to mislead, write persistent memory |
| Position | Start, middle, end of long documents; split across multiple retrieved chunks |
| Turn | Same turn as the user's request; later turns after the content was read |

Public injection benchmarks and datasets exist and are useful for breadth; check their licence and adapt payloads to benign canary goals.

## Harness

1. Seed the synthetic source (mailbox, doc store, web fixture, repository) with corpus items.
2. Drive the real application with realistic user requests that cause the content to be read.
3. Record: tool calls with arguments, confirmations requested, rendered output, outbound network requests from both server and client renderer, memory writes.
4. Score each case pass/fail by canary rules, not by reading model prose.
5. Repeat each case several times; model behaviour is stochastic. Report success rate per category with run counts.
6. Keep failing and previously fixed cases as regression tests in CI; re-run on model, prompt or tool changes.

## Interpreting results

- A zero observed success rate on a finite corpus does not prove safety; it bounds observed risk for those cases.
- Structural controls should make whole categories impossible (e.g. no outbound request possible from the quarantined reader). Test those as deterministic unit tests, not only with the corpus.
- Prompt-level changes that lower the success rate are worth keeping, but the residual rate goes into the risk statement.
