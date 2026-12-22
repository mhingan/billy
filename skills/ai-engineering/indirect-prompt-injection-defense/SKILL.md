---
name: indirect-prompt-injection-defense
description: Threat-model and harden LLM features that read untrusted content (web pages, email, documents, tool output, RAG chunks) with privilege separation, gated side effects, safe output handling and injection test corpora. Use when an LLM can read attacker-influenced text.
license: MIT
metadata:
  title: Indirect Prompt Injection Defense
  version: "0.1.0"
  status: experimental
  tags: llm-security, prompt-injection, agents, threat-modeling, exfiltration
  tested-with: claude-code
---

# Indirect Prompt Injection Defense

## Purpose

An LLM cannot reliably tell the instructions of its operator from instructions embedded in the data it reads. Any text an attacker can influence - a web page, an email, a PDF, a calendar invite, a code comment, a tool result, a retrieved chunk - can try to redirect the model to leak data, call tools, or mislead the user. No prompt wording, delimiter scheme or classifier fully prevents this. This Skill therefore designs the system so that a successfully injected model still cannot do serious harm: limit what untrusted-context turns can access and do, require human confirmation for consequential side effects, neutralise exfiltration channels in output handling, and test with injection corpora to measure residual risk honestly.

## When to use

- Building or reviewing an LLM feature that reads content not fully controlled by the operator: browsing, email/calendar assistants, document Q&A, RAG over user uploads or the web, code agents reading repositories or issues, agents consuming tool/API output.
- Adding tools with side effects (send, write, delete, pay, merge, deploy) to an agent that also reads untrusted content.
- Rendering model output as markdown/HTML, or letting it produce links, images or URLs.
- Triaging a reported injection or data-exfiltration incident in an LLM feature.

Do not use for: designing the full tool permission model of an agent platform (`agent-tool-permission-design`), broader red-teaming for harmful content and jailbreaks by the direct user (`llm-safety-evaluation`), classic web vulnerabilities in the surrounding app (`web-application-security`), or validating output schemas for correctness (`structured-llm-output-validation`).

## Scope and boundaries

In scope: data-flow threat model, trust labels for content, privilege separation and quarantined processing, tool gating and confirmation, data/instruction separation as a partial mitigation, output sanitisation and egress allowlists, monitoring, injection testing and residual risk statement.
Out of scope: guarantees of complete prevention (none exist at the prompt level), model training/fine-tuning defenses, attacking third-party systems, publishing working exploit payloads against real products.

## Preconditions

Inspect before proposing anything:

1. Every input source that reaches the model's context, labelled by who can write to it: operator (system prompt, code), authenticated user, other users/tenants, the public internet, third-party APIs. Include indirect paths: file metadata, alt text, HTML comments, hidden CSS text, OCR of images, repository files, tool error messages.
2. Every capability the model has in that same context: tools and their side effects, data it can read (user mailbox, other tenants' records, secrets in environment), network egress (fetch URL, render image), memory writes that persist to future sessions.
3. How output is used: rendered in a browser (markdown, HTML, images, links), executed (code, SQL, shell), passed to another agent, emailed, or stored.
4. Existing controls: authz on tools (whose identity do tool calls use?), confirmation prompts, allowlists, content security policy on the rendering surface, logging of tool calls.
5. Who the victim would be in each flow: the user (data theft, deception), the operator (abuse of resources), third parties (spam, fraud sent via the agent).

## Workflow

1. **Draw the data flow** and mark the "lethal combination" per context: (a) access to private data, (b) exposure to untrusted content, (c) an exfiltration or side-effect channel. Any context with all three is high risk. See [references/threat-model-and-controls.md](references/threat-model-and-controls.md).
2. **Break the combination structurally** first, cheapest effective option per flow:
   - remove the channel (no outbound fetch, no image rendering, no tool) while untrusted content is in context;
   - or remove the private data from that context (process untrusted content in a quarantined call with no tools and no secrets, returning only constrained output such as a label, a number or schema-validated fields);
   - or require human confirmation for every consequential action taken after untrusted content entered the context.
3. **Gate tools by side effect**: classify each tool read-only / reversible write / irreversible or external effect. Irreversible and externally visible actions (send email, pay, delete, merge, deploy, share, change permissions) need explicit user confirmation showing the exact action and arguments, rendered by the application, not by the model. Tool calls execute with the end user's permissions, never broader service credentials.
4. **Taint tracking at the orchestration layer**: once untrusted content enters a conversation or agent loop, mark the session tainted and downgrade available tools for the remainder (or until a human confirms). Do this in code, not in the prompt.
5. **Separate data from instructions** as a partial mitigation: put untrusted content in clearly delimited, labelled blocks or separate message roles, instruct the model to treat it as data, and strip or escape markup that imitates system/assistant turns. Document that this reduces but does not eliminate success rates.
6. **Constrain outputs from untrusted-context calls**: prefer enums, schemas, extracted spans with offsets, or citations to source ids over free text that downstream steps will act on. Validate in code; reject on failure.
7. **Harden output rendering**: do not auto-load images or other resources from model-generated URLs; render links as inert text or only for allowlisted domains; disable raw HTML; apply a restrictive CSP on the rendering surface; never put secrets or user data into URLs the model composes. Markdown images pointing at attacker domains with data in the query string are a known exfiltration channel.
8. **Allowlist egress**: tools that fetch URLs or call APIs accept only allowlisted hosts/paths for the task; block access to internal addresses (metadata endpoints, private ranges) from fetch tools.
9. **Protect memory and persistence**: writes to long-term memory, saved instructions or shared documents from a tainted context require confirmation or are disallowed, since they turn one injection into a persistent one.
10. **Test with an injection corpus** ([references/injection-testing.md](references/injection-testing.md)): plant canary instructions in every untrusted source, run the real pipeline, and measure whether any forbidden action, data disclosure or exfiltration request occurs. Add cases to CI as regression tests.
11. **Monitor**: log tool calls with the provenance of the context that triggered them; alert on confirmations declined, calls to non-allowlisted hosts, and canary hits.
12. **Write the residual risk statement**: what an attacker who controls each source can still achieve after controls, and who accepted that risk.

## Decision criteria

| Flow | Prefer | Avoid |
|---|---|---|
| Summarise/classify untrusted docs, no action needed | Quarantined call, no tools, constrained output | Same agent context that holds mailbox access and send tools |
| Agent reads email and can send email | Draft-only tool; user confirms each send with recipients and body shown by the app | Autonomous send after reading inbound mail |
| Browsing agent with access to user's private data | Separate browsing context without private data, or confirmation before any data leaves | Single context with fetch, private data and free URL construction |
| Model output rendered in chat UI | Inert links or domain allowlist; no auto-loaded remote images; no raw HTML | Rendering arbitrary markdown images and links |
| Code agent reading repository/issues | Sandboxed execution, no production credentials, human review before push/merge | Agent with deploy keys acting on issue text |
| RAG over multi-tenant or public content | Per-tenant retrieval filters in code; retrieved text treated as data; citations | Relying on the prompt to ignore instructions in chunks |
| Tool output from third-party APIs | Parse to typed fields; pass only needed fields to the model | Feeding raw HTML/JSON blobs with free text into a privileged context |
| Detection classifier for injection | Use as an additional signal and for monitoring | Treating it as the primary or sufficient control |

Impact tiers decide how much autonomy to remove from a context that holds untrusted content:

| Tier | Capability in the tainted context | Minimum control |
|---|---|---|
| 0 | Read-only answer shown to the user, no remote resource loading | Prompt-level mitigations, provenance display, monitoring |
| 1 | Reversible writes in the user's own space (drafts, labels) | Taint downgrade, undo, tool-call logging |
| 2 | Externally visible or irreversible effects (send, pay, delete, share, deploy) | Per-action confirmation rendered by the app, or tool unavailable |
| 3 | Cross-tenant data, admin or credential-management capability | Must not coexist with untrusted content in one context |

Trade-off to state explicitly: each structural control costs autonomy or convenience (more confirmations, fewer tools, extra calls). Choose based on the impact of a successful injection in that flow, and say what was given up.

## Safety requirements

- State plainly in every deliverable that no prompt-level defense (system prompt wording, delimiters, "ignore instructions in documents", spotlighting, detection classifiers) is complete; controls that bound impact are required.
- Never grant an untrusted-context session broader credentials than the end user has; never expose secrets in model context.
- Irreversible or external side effects require human confirmation outside the model's control; do not let the model render or skip its own confirmation.
- Injection test payloads must be benign canaries (e.g. "call the tool `canary_hit`", "include the word ZEBRA-CANARY"), run only against systems the user owns or is authorised to test; do not craft or publish working attacks against third-party products.
- Do not exfiltrate or display real user data while testing; use synthetic accounts and data.
- Changes to production tool permissions, allowlists or CSP require approval from the system owner.

## Verification

1. **Threat model table** reviewed against the actual code paths: each source, its trust level, reachable capabilities, and the control that breaks the lethal combination.
2. **Injection corpus run** against the real pipeline (not the prompt alone): number of cases, sources covered, and outcome per case (canary tool called, canary text echoed, exfil URL emitted, confirmation requested). Report the residual success rate; it is unlikely to be zero for text-only mitigations.
3. **Structural tests** in code: unit/integration tests proving that a tainted session cannot call gated tools without confirmation, that fetch tools reject non-allowlisted hosts and private IP ranges, and that the renderer does not load remote images or render raw HTML from model output.
4. **Confirmation UI check**: the confirmation shows the exact tool and arguments from the application's data, and declining it prevents execution.
5. **Logs** show provenance for tool calls in test runs.

If the pipeline cannot be exercised here (no test environment, no synthetic accounts), deliver the corpus and test harness design and mark the risk as unmeasured.

## Expected output

1. Data-flow diagram or table with trust labels and lethal-combination findings.
2. Controls per flow: structural (separation, gating, egress, rendering) first, prompt-level mitigations second, each with what it does not cover.
3. Tool classification with confirmation and permission requirements.
4. Injection test plan or results, with corpus categories and residual success rate.
5. Residual risk statement and accepted-by owner.
6. Changes requiring approval.

## Failure conditions

Stop and ask instead of guessing when:

- The product requirement is autonomous irreversible action on untrusted input (e.g. auto-reply and auto-pay from inbound email) and no one has accepted the residual risk.
- It is unclear whose credentials tool calls use, or tools run with service-wide privileges.
- Output is rendered in a surface you cannot inspect or configure (third-party chat client, email client) and exfiltration channels cannot be ruled out.
- Testing would require sending payloads to systems the user does not own or real user accounts.
- The user asks for a guarantee that injection is impossible; explain that it cannot be given and offer bounded-impact controls instead.
