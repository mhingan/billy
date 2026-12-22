# DSAR and erasure engineering notes

Engineering guidance, not legal advice. Article references are to Regulation (EU) 2016/679 (https://eur-lex.europa.eu/eli/reg/2016/679/oj); which rights apply to a given request, and any exemptions, are decided by the controller's privacy owner.

## Request types and what the system must do

| Right (article) | System capability |
|---|---|
| Access (Art. 15) | Locate all data for the subject, produce a copy, plus processing information supplied by the privacy owner (purposes, recipients, retention) |
| Rectification (Art. 16) | Update in the source of truth and propagate to derived copies |
| Erasure (Art. 17) | Delete or irreversibly anonymise in every store and processor, subject to owner-approved exceptions |
| Restriction (Art. 18) | Flag the subject so processing other than storage stops; jobs and pipelines must honour the flag |
| Portability (Art. 20) | Export data the subject provided, in a structured, commonly used, machine-readable format |
| Objection (Art. 21) | Stop specific processing (e.g. direct marketing) and record the objection so it survives re-imports |

## Pipeline

1. **Intake**: one channel creating a request record: id, type, received timestamp, due date, status, verified flag, assigned owner. The record itself contains the minimum needed and has its own retention.
2. **Verify identity** proportionately: an authenticated session or confirmation via an existing verified contact point is usually enough; avoid collecting identity documents unless the owner requires it.
3. **Resolve identifiers**: from the primary account, gather user id, emails (current and historical), phone, device ids, external ids at processors. Persist the resolved set in the request record for the duration of the request only.
4. **Fan out**: one task per store and processor from the inventory, each idempotent and retryable, reporting `done`, `not_found` or `failed` with counts. The request completes only when every task reports.
5. **Assemble export** (access/portability): one archive with a manifest listing each source and category; JSON for nested data, CSV for tabular; exclude internal secrets, other people's data and owner-ruled exemptions; deliver over an authenticated, expiring channel.
6. **Erase**: per store, hard delete or anonymise per the inventory; delete derived data (search documents, caches, ML features, recommendation profiles); call processor deletion APIs and store the response id.
7. **Tombstone**: write a suppression entry keyed by a keyed hash (HMAC) of each identifier, so that late events, re-imports from processors and backup restores can be filtered. The tombstone must not itself be a convenient re-identification table; keep the HMAC key in a secret manager.
8. **Close**: record completion time and per-task evidence; notify the requester via the verified channel.

## Hard places

| Location | Approach |
|---|---|
| Backups and snapshots | Usually not edited per record; restrict access, let them expire on the documented schedule, re-apply tombstones on restore. Owner confirms acceptability. |
| Append-only event logs / streams | Keyed topics: produce a tombstone record and rely on compaction; non-keyed topics: rely on retention and keep personal data out of payloads (store references, not values). |
| Data warehouse | Delete by identifier across all tables including snapshots and derived marts; table formats with delete files need compaction or vacuum to remove data physically. |
| Application logs | Prefer never logging personal data; otherwise rely on short sink retention and document it. Per-record log deletion is often impractical. |
| Search and vector indices | Delete by subject id; embeddings derived from personal text are personal data too. |
| ML models trained on the data | Record which datasets fed which models; retraining or model removal policy is an owner decision. |
| Caches and CDNs | Invalidate by key; ensure TTLs are short for personal data. |
| Email, CRM, support, analytics SaaS | Use their deletion or user-deletion APIs; keep request ids as evidence; note their own backup retention. |
| Financial / audit records | Often subject to legal retention duties; owner decides which fields remain; anonymise what is not required. |

## Pseudonymisation vs anonymisation checklist

Before calling a dataset anonymous, confirm with evidence:

- No direct identifiers remain (names, emails, account ids, device ids, IPs, precise timestamps tied to events a person could be known for).
- Quasi-identifier combinations (postcode + birth date + gender, rare job titles, precise locations) are generalised or suppressed so small groups cannot be singled out.
- The dataset cannot be linked back via a key held elsewhere in the organisation; if a key exists, it is pseudonymised, not anonymous.
- Free-text fields are removed or reviewed; they commonly contain identifiers.
- The assessment, date and reviewer are recorded and re-done when the dataset changes.
