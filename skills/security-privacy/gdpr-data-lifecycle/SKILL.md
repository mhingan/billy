---
name: gdpr-data-lifecycle
description: Engineer the personal data lifecycle for GDPR-style obligations - data inventory, minimisation, retention enforcement, access/export/erasure requests across databases, backups, logs, analytics and processors. Use when building or auditing how a system stores and deletes personal data.
license: MIT
metadata:
  title: GDPR Data Lifecycle Engineering
  version: "0.1.0"
  status: experimental
  tags: privacy, gdpr, data-retention, dsar, erasure, pseudonymization
  tested-with: claude-code
---

# GDPR Data Lifecycle Engineering

## Purpose

Privacy obligations fail in engineering, not in policy documents: the user deleted from the primary database still sits in the analytics warehouse, the support tool, a search index, last month's logs and a processor's system. This Skill gives engineers a repeatable way to know where personal data lives, keep only what has a recorded purpose, enforce retention automatically, fulfil access, portability and erasure requests across every copy, and prove it.

**This is engineering guidance, not legal advice.** The agent does not decide lawful bases, retention periods, whether an exemption applies, or whether a breach is notifiable. Those decisions belong to the controller's privacy or legal function (e.g. the DPO); the agent records them as inputs and implements them. Primary source: Regulation (EU) 2016/679, https://eur-lex.europa.eu/eli/reg/2016/679/oj ; guidance from the European Data Protection Board (https://www.edpb.europa.eu) and national supervisory authorities.

## When to use

- Building or auditing a data inventory / data map for a system or feature.
- Implementing data subject request (DSAR) handling: access, export (portability), rectification, erasure, restriction.
- Designing retention schedules and the jobs that enforce them.
- Adding a new data store, analytics pipeline, log sink or third-party processor that receives personal data.
- Choosing between pseudonymisation and anonymisation for analytics, testing or ML datasets.

Do not use for: tenant isolation (use `multi-tenant-isolation`), threat enumeration (use `threat-modeling-stride`), secret handling (use `secrets-management`), backup system design itself (use `backup-disaster-recovery`), or object storage lifecycle mechanics beyond personal data (use `file-storage-lifecycle`). Cookie consent banners and other browser-side consent mechanics are a web concern; this Skill covers the backend recording and honouring of consent state.

## Scope and boundaries

In scope: inventory, data classification, minimisation in schemas and logs, retention enforcement, DSAR pipelines, erasure propagation to every copy and processor, pseudonymisation/anonymisation techniques, verification and evidence.
Out of scope: legal interpretation, lawful basis selection, records-of-processing ownership, DPIA sign-off, contract terms with processors, breach notification decisions, other regimes' specifics (CCPA/CPRA, LGPD and others share many mechanics; the human owner confirms which apply).

## Preconditions

Inspect before proposing anything:

1. **Existing records**: records of processing (Art. 30), data inventory, retention policy, privacy notice, DPA list of processors. Ask for them; do not reconstruct legal content.
2. **Data stores**: primary databases, replicas, caches, search indices, object storage, data warehouse/lake, event streams and their retention, logs and APM, error trackers, email and CRM tools, support desk, feature flag and analytics SDKs, ML feature stores, backups and snapshots.
3. **Identifiers**: how a person is keyed across systems (user id, email, device id, cookie id, phone). Erasure and access depend on finding every key.
4. **Data flows to processors**: which third parties receive which fields, and whether they expose deletion or export APIs.
5. **Decisions already made by humans**: lawful basis per purpose, retention period per data category, legal holds, exemptions. Missing decisions are blockers, not things to fill in.

## Workflow

1. **Build the inventory** using [assets/data-inventory-template.md](assets/data-inventory-template.md): per store and field group, the data category, special-category flag (Art. 9), subject type, purpose, lawful basis (recorded by the human owner), source, retention period, deletion mechanism, processors receiving it, owner. Derive it from code and schemas (`rg -n -i "email|phone|address|birth|ssn|passport|ip_address|lat|lng|device_id"` plus migration files), not from memory.
2. **Minimise**: for each field without a recorded purpose, propose removal or not collecting it. Remove personal data from logs, URLs, metrics labels and error reports (structured logging with an allowlist of fields; redaction at the logger, not at the sink). Truncate or coarsen where full precision is not needed (IP to network prefix, birth date to year, location to region).
3. **Encode retention as code**: a schedule table or config with category, period, clock start event (account closure, last activity, contract end), and action (delete, anonymise, archive). Then a scheduled job per store: idempotent, batched, logs counts not contents, alerts on failure, respects legal holds. Use native TTL where it exists (object lifecycle rules, stream retention, index lifecycle policies, log retention settings) and verify the configured values.
4. **Build the DSAR pipeline** ([references/dsar-and-erasure.md](references/dsar-and-erasure.md)):
   - Intake and identity verification (proportionate; do not collect more data to verify than you hold).
   - Locate: resolve all identifiers for the subject, fan out to every store and processor from the inventory.
   - Access/export: machine-readable, commonly used format (JSON or CSV) covering the data the subject provided and observed data; exclude other people's personal data and items the human owner has ruled exempt.
   - Erasure: delete or irreversibly anonymise in each store, propagate to processors via their APIs, record a tombstone (non-personal request id and timestamp, or a keyed hash of the identifier) so restores and late-arriving events can be re-suppressed.
   - Track deadlines: the regulation sets one month, extendable in some cases (Art. 12(3)); the owner decides extensions.
5. **Handle backups explicitly**: immutable backups usually cannot be edited per record. A common approach, discussed in supervisory authority guidance, is to keep backups on their normal expiry, restrict access, and re-apply erasures from the tombstone list on any restore. Document the backup retention period so the maximum residual period is known. The human owner confirms this approach is acceptable.
6. **Choose pseudonymisation or anonymisation** (decision table). Pseudonymised data is still personal data (Art. 4(5)); anonymous data is out of scope only if re-identification is not reasonably likely (Recital 26).
7. **Wire new systems in**: a new store or processor is not done until it appears in the inventory, the retention job and the DSAR fan-out. Add a CI or review check where possible (e.g. schema migrations adding fields matching personal-data patterns require an inventory update).
8. **Verify** as below and produce the output.

## Decision criteria

| Need | Technique | Still personal data? | Notes |
|---|---|---|---|
| Join records across datasets without exposing identity to analysts | Keyed hashing (HMAC with a secret key held separately) or tokenisation vault | Yes (pseudonymised) | Plain unsalted hashes of emails or phone numbers are reversible by lookup; rotate or destroy the key to sever linkage |
| Aggregate statistics | Aggregation with minimum group sizes; noise addition or differential privacy for published outputs | Usually no, if small groups and outliers are suppressed | Validate against singling out, linkability and inference |
| Test or staging data | Synthetic data, or production data masked with format-preserving substitution | Masked data can remain personal if any direct or quasi-identifier survives | Prefer synthetic; never copy production personal data to dev without owner approval |
| Erasure where references must remain (ledger, audit) | Replace identifying fields with a stable non-identifying surrogate value; keep the record | No for the erased fields, if no other field identifies | Confirm with owner which fields a legal retention duty requires to keep |
| Erasure across encrypted stores you cannot edit | Crypto-shredding: per-subject or per-tenant data keys, destroy the key | Depends on key destruction being complete and verified | Only works if designed in before data is written |

Retention enforcement:

| Store type | Enforcement mechanism |
|---|---|
| Relational DB | Scheduled batched delete/anonymise job; partition dropping for time-series tables |
| Object storage | Lifecycle rules by prefix and age; object tags for per-subject deletion |
| Streams (Kafka etc.) | Topic retention; compaction with tombstones for keyed topics |
| Search / vector index | Delete-by-query in the erasure flow; rebuild from source after bulk deletes |
| Logs / APM | Sink retention settings; avoid personal data in logs so retention is not the only control |
| Warehouse / lake | Partition expiry; delete support in table format (e.g. merge/delete in lakehouse formats) plus file compaction so deleted rows are physically removed |
| Processors | Their deletion API or documented retention; record evidence of the request |

## Safety requirements

- Never decide or invent a lawful basis, retention period, exemption or breach notifiability; record "decision required from <owner>" and stop that branch.
- Running erasure, retention or anonymisation jobs against production data is irreversible: require explicit human approval of the job, target and dry-run counts.
- Do not copy, export or print real personal data while inspecting; use schemas, counts and synthetic examples.
- Never send DSAR exports to an unverified requester; identity verification is part of the pipeline.
- Legal holds override retention and erasure; the job must check holds and the agent must not remove a hold.
- A discovered unintended exposure of personal data is a potential breach (Art. 33 timelines can be short): report it to the human owner immediately with facts, not conclusions.

## Verification

Provide evidence, not assertions:

1. Inventory coverage: every table/collection and every outbound processor integration found in code maps to an inventory row; list unmapped ones.
2. Retention: dry-run of each job against a test dataset shows the expected counts per category; configured TTLs (bucket lifecycle, topic retention, log retention) are shown from config or IaC, not assumed.
3. Erasure end-to-end test with a synthetic subject seeded into every store: after the erasure flow, searches by every identifier return nothing in DB, cache, search, warehouse and logs within their documented windows, processor calls are recorded, and a tombstone exists.
4. Restore test: restoring a backup into an isolated environment and re-applying tombstones removes the erased subject.
5. Access/export test: the synthetic subject's export contains each inventory category held for them and no other subject's data.
6. Logs: a test or log query shows no emails, tokens or other configured personal fields in application logs.

If a store or processor cannot be tested here, mark it "unverified" with the reason and owner; do not claim compliance.

## Expected output

1. Disclaimer line: engineering guidance, not legal advice; decisions pending from named owners.
2. Data inventory (filled template) with gaps flagged.
3. Minimisation changes proposed or made (schemas, logging, collection points).
4. Retention schedule as code and the enforcement jobs/config per store.
5. DSAR pipeline design or changes: intake, verification, fan-out, export format, erasure per store, tombstones, deadline tracking.
6. Backup and processor handling with residual periods stated.
7. Verification evidence gathered, outstanding checks, and approvals needed.

## Failure conditions

Stop and ask instead of guessing when:

- Lawful basis, retention period or exemption for a data category is not recorded and the design depends on it.
- A store holding personal data has no deletion capability and no owner (shadow copies, exports on shared drives).
- A processor has no deletion mechanism or contract information is unavailable.
- The request is to erase data under legal hold, or to keep data indefinitely "just in case".
- Signs of an unreported exposure or unlawful processing are found.
