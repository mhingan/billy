# Threat model and controls

Background reading (primary sources, not reproduced here): OWASP Top 10 for LLM Applications (prompt injection, insecure output handling, excessive agency), https://genai.owasp.org/ ; Simon Willison's writing on prompt injection and the "lethal trifecta"; published design patterns for securing LLM agents against prompt injection (dual-LLM / quarantined model, plan-then-execute, action selector). Check current versions before citing.

## Source trust levels

| Level | Examples | Assume |
|---|---|---|
| Operator | System prompt, application code, curated tool descriptions | Trusted, but version-controlled and reviewed |
| Authenticated user (self) | The user's own typed message | Trusted for their own data, not for other users' data |
| User-owned but externally written | User's inbox, calendar, shared drive, uploaded files | Untrusted: anyone who can email or share with the user writes here |
| Other tenants / users | Comments, tickets, shared workspace content | Untrusted |
| Public internet | Web pages, search results, package READMEs, issues | Untrusted, adversarial |
| Third-party tool/API output | SaaS API responses, scraped data, error messages | Untrusted text even when the API is trusted for availability |

## Attacker goals and channels

| Goal | Typical channel | Structural control |
|---|---|---|
| Exfiltrate private data | Markdown image or link with data in URL; fetch tool; email/send tool; writing to a shared doc | No auto-loaded remote resources; egress allowlist; confirm sends; quarantine untrusted reading |
| Perform unwanted action | Any side-effect tool | Side-effect classification, confirmation, least privilege, taint downgrade |
| Mislead the user | Summary or answer content | Citations to source ids, showing provenance, warning when content is untrusted |
| Persist | Memory writes, saved instructions, edited files read in later sessions | Confirm or block persistence from tainted contexts |
| Pivot to other agents | Output passed as input to another agent with more privileges | Treat inter-agent messages as untrusted; typed interfaces |
| Resource abuse | Loops, mass tool calls | Budgets, rate limits, max steps |

## Architecture patterns

- **Quarantined reader**: a call with no tools and no private data reads untrusted text and returns only constrained output (labels, extracted fields validated against a schema). The privileged orchestrator consumes that output as data, never as instructions.
- **Plan then execute**: the plan (tool sequence) is fixed from trusted input before untrusted content is read; untrusted content can fill parameters but not add steps. Parameters are still validated.
- **Action selector**: the model can only choose among predefined actions with no free-form arguments derived from untrusted text.
- **Human in the loop**: application-rendered confirmation with exact arguments for consequential actions.
- **Least privilege identity**: tools act as the end user with scoped tokens; no shared admin credentials.

Each pattern reduces capability; pick per flow based on impact.

## Prompt-level mitigations (partial)

- Delimit and label untrusted content; place it in a distinct role or block.
- Escape or strip sequences imitating chat role markers, tool-call syntax, or system headers.
- Instruct the model that content inside the block is data. Some models are trained to give tool results lower authority; this helps but has been repeatedly bypassed.
- Injection detection classifiers on inputs and outputs: useful for monitoring and raising friction, with false negatives and false positives.

None of these is sufficient alone. Record measured residual success rates from testing.

## Output handling checklist

- Markdown renderer: disable raw HTML; block or proxy images; no auto-fetch of link previews for model-generated URLs.
- Links: show full destination; allowlist domains or render as plain text for untrusted-context answers.
- CSP on the chat surface restricting `img-src`, `connect-src`, `frame-src`.
- Never let the model construct URLs containing user data, tokens or conversation content.
- Code/SQL/shell from the model is executed only in a sandbox with no secrets, or after review.
