# Broker workflow (Pact as the example)

Command names below follow the Pact Broker CLI; flags differ between CLI versions and hosted brokers, so check `pact-broker help <command>` for the version pinned in the project. Primary docs: https://docs.pact.io/pact_broker

## Consumer pipeline

1. Run consumer contract tests -> contract files written locally.
2. Publish with the consumer version (git SHA) and branch:
   `pact-broker publish ./pacts --consumer-app-version $GIT_SHA --branch $GIT_BRANCH`
3. Before deploying to an environment:
   `pact-broker can-i-deploy --pacticipant web-app --version $GIT_SHA --to-environment production`
   Non-zero exit means a provider version in that environment has not successfully verified this consumer version.
4. After a successful deploy:
   `pact-broker record-deployment --pacticipant web-app --version $GIT_SHA --environment production`

## Provider pipeline

1. Verify contracts selected by consumer version selectors, typically:
   - the consumers' main branch,
   - versions currently deployed or released to any environment,
   - optionally matching feature branches.
2. Enable pending pacts so new, never-verified expectations report but do not fail the provider build.
3. Publish verification results with the provider version and branch (only from CI, not locally).
4. `can-i-deploy` and `record-deployment` for the provider exactly as for the consumer.

## Change-triggered verification

Configure a broker webhook on "contract requiring verification published" that triggers the provider verification job for the specific consumer version. This makes consumer feedback fast without running provider builds on every consumer commit.

## Order of operations for a breaking change

1. Provider adds the new field/endpoint while keeping the old one (expand).
2. Consumer switches to the new field; publishes a contract that no longer uses the old one.
3. Once all deployed consumer versions have stopped using the old field (check in the broker), the provider removes it; verification of deployed versions confirms it.

## Common mistakes

| Mistake | Effect |
|---|---|
| Tagging only by environment name, never recording deployments | Gate checks stale or wrong versions |
| Verifying only "latest" contracts | Provider breaks a consumer version that is still deployed |
| Publishing verification results from laptops | Broker shows passing results for uncommitted code |
| Contract per test file with duplicated interactions | Noise and conflicting expectations |
