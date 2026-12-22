# Discovery techniques

Commands below are read-only. Prefer `rg` (ripgrep) where available; `git grep` works inside repositories and respects tracked files only.

## Entry points by ecosystem (search starting points)

| Ecosystem | Look for |
|---|---|
| Python | `if __name__ == "__main__"`, `[project.scripts]` / `console_scripts`, Django `urls.py`, Flask/FastAPI `@app.route` / `@router.get`, Celery `@shared_task` and beat schedule, `manage.py` commands |
| Node/TS | `"main"`, `"bin"`, `"scripts"` in package.json, `app.get(` / `router.`, Next.js `pages/` or `app/` routes, `exports.handler`, queue `consumer`/`subscribe` |
| Java/Kotlin | `public static void main`, `@SpringBootApplication`, `@RestController`, `@Scheduled`, `@KafkaListener`, `@JmsListener`, `web.xml` servlets |
| Go | `func main()` under `cmd/`, `http.HandleFunc`, router registrations, `cobra.Command` |
| .NET | `Program.cs`, `MapControllers`, `[Route]`, `IHostedService`, Hangfire/Quartz jobs |
| Ruby | `config/routes.rb`, `bin/`, Rake tasks, Sidekiq workers |
| Ops | Crontabs, Kubernetes `CronJob`, systemd units, CI scheduled workflows, DB triggers and stored procedures |

## Hotspots

```bash
# churn per file over a window (adjust window to the history available)
git log --since=12.months --format= --name-only | sort | uniq -c | sort -rn | head -50
# history depth check
git rev-list --count HEAD ; git log --reverse --format=%ad --date=short | head -1
# authors per file (knowledge concentration / bus factor)
git shortlog -sn -- path/to/file
# change coupling: commits touching both files
comm -12 <(git log --format=%H -- a.py | sort) <(git log --format=%H -- b.py | sort) | wc -l
```

Complexity proxies: lines of code, maximum indentation depth, or cyclomatic complexity from a linter already configured in the project (for example radon for Python, eslint complexity rule, gocyclo). Rank by churn and complexity percentiles rather than an invented composite score, and state the method.

Caveats: renames split history (`git log --follow` works per file only); bulk formatting commits and vendored code inflate churn - exclude them by path or by commit.

## "Is it used?" search checklist

1. Direct references: symbol name, import path.
2. String-based: the name in quotes (dynamic dispatch, reflection, `getattr`, DI containers, routing by string, serializers).
3. Configuration: YAML/JSON/XML/properties, DI wiring, plugin registries, feature-flag configs.
4. Templates and front-end code calling back-end routes.
5. Infrastructure: cron, CI, Dockerfiles, IaC referencing the script or binary.
6. Outside the repository: other services, data pipelines, BI reports, partner integrations - ask owners; check API gateway or access logs if available read-only.
7. Runtime evidence: coverage from a production-like run, request logs, metrics.

Report the checklist items covered. "No references found in 1-5" is a medium-confidence finding at best.

## Implicit contract inventory

For each externally visible artefact, record name, producer, known consumers, and how a break would be noticed:

- Database tables/columns read by other services, reports or ETL.
- File outputs (CSV columns, filenames, directories) and inbound file formats.
- Message topics and payload fields; HTTP response fields and status codes clients branch on.
- Log lines or metric names used by alerts or dashboards.
- Environment variable and config key names used by deploy tooling.
- Timing and ordering assumptions (jobs that must run before others, idempotency expectations).

## System map template

| Component | Kind | Entry points | Talks to | Data stores | Tests | Confidence | Evidence |
|---|---|---|---|---|---|---|---|
| billing-worker | queue consumer | `invoices.created` consumer | payments API | `invoices` table | unit only | High | `worker/consumer.py:42`, CI job `test-worker` |
