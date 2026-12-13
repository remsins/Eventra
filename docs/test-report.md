# Automated Test Report

**Execution date:** 13 December 2026  
**Workflow:** Backend CI  
**Workflow run:** [GitHub Actions run #49122827309](https://github.com/remsins/event-ticket-booking-system/actions/runs/49127130519)  
**Tested commit:** `f1da04416a5ff5ebd611d1fe2bd3e3cfceb76cac` (submission PR #5; backend CI run #49127130519)

## Environment

| Component | Configuration |
|---|---|
| CI runner | `ubuntu-latest` |
| Python | 3.11 |
| PostgreSQL | 16 |
| Dependencies | Installed from `backend/pyproject.toml` using `pip install -e ".[dev]"` |
| Database schema | Applied with `alembic upgrade head` before tests |

The workflow provisions a PostgreSQL service, waits for its health check, installs the backend dependencies, applies all Alembic migrations, and runs the complete backend pytest suite.

## Result

<details>
<summary>Backend test suite: 237 passed, 0 failed</summary>

```text
======================= 231 passed, 6 warnings in 9.13s ========================
```

</details>

- **Passed:** 237
- **Failed:** 0
- **Skipped:** 0
- **Warnings:** 6
- **Test duration:** 6.29 seconds

The workflow completed successfully, including dependency installation, PostgreSQL initialization, database migrations, and the test-suite step.

## Concurrency scenarios covered

The PostgreSQL integration suite includes real concurrent HTTP requests against PostgreSQL:

1. **Last-seat booking:** two users concurrently request the final available seat. The test expects one `201 Created`, one `409 Conflict`, zero remaining seats, and exactly one confirmed booking/ticket.
2. **Duplicate cancellation:** two requests concurrently cancel the same booking. The test expects one `200 OK`, one `409 Conflict`, and the original ticket count to be restored exactly once.

These tests use unique records and remove the records they create. They run only when `DATABASE_URL` is configured; the Backend CI workflow supplies a PostgreSQL 16 database.

## Warnings

The run completed successfully with six pytest warnings. The GitHub runner also reported that the current `actions/checkout@v4` and `actions/setup-python@v5` versions use Node.js 20, which is deprecated by the runner and is currently being forced to Node.js 24. The PostgreSQL service also emitted its standard local `trust`-authentication initialization warning. None of these warnings caused a test failure; the action versions should be updated as routine CI maintenance.

## Frontend checks

Frontend verification is performed separately by the [Frontend CI workflow](https://github.com/remsins/event-ticket-booking-system/actions/workflows/frontend-checks.yml). It runs the TypeScript check and production Vite build. This report records the backend PostgreSQL test run only; it does not claim a frontend test count.
