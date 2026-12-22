# Leaked secret response runbook

Use this as soon as a real credential is known or suspected to have reached a place outside its owner's control. Speed matters most for public exposure: automated scanners watch public code hosts and package registries continuously.

## 0. Do not

- Do not start by deleting the commit, force-pushing, or making the repository private. That hides evidence and does not revoke anything.
- Do not test the credential against the provider.
- Do not paste the value into the incident channel or ticket. Use its name, location and fingerprint.

## 1. Contain: revoke or rotate (first, always)

| Secret type | Containment |
|---|---|
| Cloud access key | Deactivate the key, create a replacement for the workload (or move to workload identity), then delete the old key after verification |
| Database password | Create a new credential or user, deploy, revoke the old one; for dynamic secrets, revoke the lease |
| Third-party API token | Revoke in the provider console, issue a new token with minimal scope |
| OAuth client secret | Rotate the client secret; consider revoking issued refresh tokens |
| Signing key (JWT, webhook) | Publish new key, switch signers, retire old key from verifiers; all tokens signed with the old key become suspect |
| TLS private key | Reissue certificate with a new key, revoke the old certificate |
| SSH / deploy key | Remove the public key from all authorised locations, issue a new key pair |
| Encryption key (KMS data key) | Rotate the key and re-encrypt affected data; the old ciphertext was readable by whoever had the key |

If revocation will cause an outage, the owner decides the timing, but for public exposure the recommendation is revoke now and accept the outage.

## 2. Investigate misuse

- Define the exposure window: first commit/log time to revocation time.
- Query the provider's audit trail for that identity in the window (cloud audit logs, API provider usage logs, database connection logs).
- Look for: unfamiliar source IPs, new resources created, permission changes, data reads at unusual volume.
- Record queries run and results. If misuse is found, this becomes a security incident with its own response and possibly notification duties (see `gdpr-data-lifecycle` for personal-data breaches); escalate to the humans who own that decision.

## 3. Remove from the current tree

- Replace the literal with a reference to the secret manager.
- Remove from CI logs (delete affected job logs if the platform allows), build caches and container images (rebuild and delete old tags).
- Remove from tickets, chat and documents where it was pasted, where the tool supports deletion.

## 4. Decide on history cleanup (optional, after rotation)

History rewriting (`git filter-repo`, BFG Repo-Cleaner) is hygiene, not remediation:

- Existing clones, forks, mirrors, CI caches and the hosting provider's cached views may retain the objects.
- Pull request refs and some provider-side caches may need provider support to purge.
- It changes every commit id after the leak and requires all collaborators to re-clone.

Do it only with explicit approval, when the repository is likely to be shared further (e.g. open-sourcing) or policy requires it.

## 5. Prevent recurrence

- Pre-commit scanning on developer machines and mandatory scanning in CI.
- Push protection at the code host where available.
- Move the secret type to dynamic or short-lived credentials if possible.
- Short blameless note: how it leaked, why controls did not catch it, which control was added.
