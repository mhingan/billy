---
name: secrets-management
description: Find, rotate, store and inject application secrets safely - secret managers and KMS, runtime injection, pre-commit scanning and leaked-credential response where rotation comes first. Use when handling credentials in code, config, CI or after a secret leak.
license: MIT
metadata:
  title: Secrets Management
  version: "0.1.0"
  status: experimental
  tags: security, secrets, credentials, vault, kms, incident-response
  tested-with: claude-code
---

# Secrets Management

## Purpose

A secret is compromised the moment it reaches a place its owner does not control: a commit, a CI log, a container layer, a chat message, an error report. Deleting it afterwards does not un-leak it. This Skill finds secrets without re-exposing them, moves them into a managed store, injects them at runtime with least privilege, prevents recurrence with scanning, and runs leak response in the only order that works: revoke or rotate first, clean up second.

## When to use

- Auditing a repository, image or CI configuration for hard-coded credentials.
- Moving secrets from `.env` files, config files or CI variables into a secret manager (HashiCorp Vault, AWS Secrets Manager, GCP Secret Manager, Azure Key Vault, Kubernetes Secrets with external sync, Doppler, 1Password).
- Designing rotation, injection (environment, mounted files, sidecar/agent, SDK fetch) or workload identity for a service.
- Adding pre-commit and CI secret scanning.
- Responding to a leaked secret: pushed commit, public repository, log line, screenshot, pasted into a ticket or LLM prompt.

Do not use for: choosing cryptographic algorithms or reviewing encryption code (use `cryptography-implementation-review`), IAM policy design (use `aws-iam-least-privilege`), CI pipeline hardening beyond secret handling (use `github-actions-security-hardening`), or user password storage and login flows (use `authentication-flow-design`).

## Scope and boundaries

In scope: secret discovery, classification, storage, access control, runtime delivery, rotation design, scanning, leak response procedure.
Out of scope: rotating or revoking credentials in live systems without human approval, rewriting shared git history, contacting third parties (providers, customers) about a leak; the agent prepares these, humans execute or approve.

## Preconditions

Inspect before proposing anything:

1. **Inventory of secret types** in use: database credentials, cloud access keys, API tokens for third parties, signing keys (JWT, webhooks), TLS private keys, encryption keys, SSH/deploy keys, OAuth client secrets.
2. **Where they live today**: repository files (`.env*`, `config/*`, `docker-compose*.yml`, Helm values, Terraform state and `*.tfvars`), CI variables, container images, developer machines, wikis.
3. **Runtime platform**: Kubernetes, ECS, serverless, VMs, PaaS; which workload identity it offers (IRSA/EKS Pod Identity, GKE Workload Identity, Azure managed identity, instance profiles, SPIFFE).
4. **Existing secret manager** and how applications authenticate to it. Prefer extending what exists over introducing a second store.
5. **Ownership**: for each secret, who can rotate it at the provider and what breaks when it changes.

Never print secret values while inspecting. Refer to secrets by name, file and line.

## Workflow

1. **Scan without revealing**: run `python3 scripts/scan_secrets.py <paths>`. It prints file:line, rule id and a redacted fingerprint (short prefix and length), skips binary files and `.git`, and exits 1 on findings. It is a heuristic; for git history and broader coverage use a dedicated scanner such as gitleaks or trufflehog if the project allows it. When showing results, never paste the matched value.
2. **Triage each finding**: real, test fixture or dummy value; secret type; environment (prod, staging, dev); whether it was ever pushed to a remote, built into an image, or logged. Anything pushed or shared is treated as leaked.
3. **If a real secret was exposed, switch to leak response** ([references/leak-response.md](references/leak-response.md)) before any refactoring. Order: revoke/rotate -> check for misuse -> remove from current code -> decide on history cleanup -> prevent recurrence.
4. **Choose storage** with the decision table below. One authoritative store per secret; everything else is a cache with a TTL.
5. **Design access**: one identity per workload, policy granting read on only its own secret paths, no human-shared credentials for services. Use workload identity to authenticate to the manager instead of a bootstrap secret wherever the platform supports it.
6. **Choose injection** (decision table): prefer short-lived, dynamically issued credentials (database secrets engines, cloud STS) over static ones; prefer mounted files or SDK fetch over environment variables for high-value secrets, because environment variables leak into child processes, crash dumps and debug endpoints.
7. **Design rotation** per secret: dual-credential overlap (create new, deploy, verify, revoke old), schedule or trigger, owner, and a tested runbook. A secret that has never been rotated should be assumed to be unrotatable until a rehearsal proves otherwise.
8. **Remove secrets from code**: replace with references (secret name/path), update `.gitignore` for local env files, provide `.env.example` with dummy values only, and delete secrets from CI logs and build args.
9. **Prevent recurrence**: pre-commit hook (gitleaks, detect-secrets, trufflehog or this script), CI scanning on every pull request, provider push protection where available (e.g. GitHub secret scanning push protection), and log redaction for known secret fields.
10. **Verify** as below and produce the output.

## Decision criteria

Storage:

| Situation | Prefer | Avoid |
|---|---|---|
| Cloud-native workloads on one provider | Provider secret manager + workload identity | Long-lived access keys in env vars |
| Multi-cloud or on-prem, need dynamic DB credentials | Vault (or equivalent) with dynamic secrets engines | Static shared DB passwords |
| Kubernetes | External secrets sync or CSI driver from a manager; encryption at rest for etcd | Plain `Secret` manifests committed to git |
| GitOps needs encrypted values in git | SOPS or sealed secrets with KMS-held keys, access-reviewed | Base64 "encoding" treated as protection |
| Encryption keys for data | KMS (keys never leave HSM-backed service), envelope encryption | Data keys stored next to the data |
| Developer local setup | Fetch from manager via CLI with personal identity, or dev-only credentials | Production secrets on laptops |

Injection:

| Method | Exposure | Rotation without restart | Use for |
|---|---|---|---|
| Environment variable | Process env, children, crash reports, `/proc` | No | Low-value config, legacy apps |
| Mounted file (tmpfs, CSI, agent) | File permissions | Yes, if app re-reads | Most service secrets |
| SDK fetch at runtime with cache | Memory only | Yes | High-value or frequently rotated secrets |
| Dynamic short-lived credentials | Expire automatically | Built in | Databases, cloud APIs |

Leak response priority:

| Exposure | Action order |
|---|---|
| Public repo, public paste, public image | Revoke/rotate immediately (minutes), then investigate; assume automated scrapers already have it |
| Private repo or internal log, limited readers | Rotate same day, review access logs for the window |
| Local only, never committed or shared | Remove; rotation optional by owner decision |

Trade-off to state explicitly: history rewriting (`git filter-repo`, BFG) reduces future accidental discovery but does not remediate exposure; forks, clones, caches, CI logs and pull request refs keep the old objects, and it disrupts every collaborator. It is optional hygiene after rotation, never a substitute.

## Safety requirements

- Never print, log, echo or paste a secret value, including in findings, commit messages, PR descriptions or chat. Use name, location and fingerprint.
- Revoking or rotating a production credential can cause an outage: prepare the exact steps and blast radius, then obtain explicit human approval unless a pre-approved runbook covers it. For a public leak, recommend immediate rotation and say so plainly.
- Rewriting shared git history (force push) requires explicit human approval and coordination with all clone owners.
- Do not test whether a found credential works by calling the provider with it; that is use of a credential, can trigger alerts and may be unauthorized. Use the provider's own verification or revocation tooling under the owner's control.
- Do not move secrets into a new store, change access policies, or disable scanning without approval of the owner.

## Verification

Provide evidence, not assertions:

1. `python3 scripts/scan_secrets.py .` (and the project's scanner on full history, if available) reports no unexplained findings; remaining findings are documented as false positives with an allow pragma or baseline entry.
2. Rotated secrets: provider console or CLI shows the old credential revoked/disabled (state the check, not the value) and the service is healthy on the new one.
3. Access logs for the exposure window reviewed (e.g. CloudTrail for an AWS key, provider audit log for an API token); record the query and result.
4. Pre-commit hook installed and CI job failing on a planted fake secret built in a test (not a real one).
5. Application starts with secrets only from the manager: grep shows no literal secret values in config, and `.env` files are ignored by git (`git check-ignore -v .env`).
6. Workload policy grants access only to its own secret paths (policy document reviewed).

If a check needs production access you do not have, list it as outstanding for the owner; do not claim it passed.

## Expected output

1. Findings: file:line, rule, fingerprint, classification (real/test/false positive), exposure assessment. No values.
2. For leaks: incident timeline, rotation steps with owners and approval status, misuse investigation result, history cleanup decision.
3. Target design: store per secret type, access policy, injection method, rotation plan.
4. Code and config changes made (paths), example env files and ignore rules.
5. Prevention: hooks and CI jobs added, how to run them.
6. Verification evidence gathered and checks outstanding; actions awaiting human approval.

## Failure conditions

Stop and ask instead of guessing when:

- A real production credential is found and nobody with authority to rotate it is identified.
- The secret's consumers are unknown, so rotation could break unidentified systems.
- The request is to purge history or force-push a shared branch as the remediation.
- The request is to validate a found credential by using it, or to share it with someone.
- Secrets appear in a system you cannot inspect (third-party logs, SaaS tool); report the exposure instead of assuming it is contained.
