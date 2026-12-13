# Automated Test Report

**Execution date:** 13 December 2026  
**Workflow:** Backend CI  
**Workflow run:** [GitHub Actions run #49122827309](https://github.com/remsins/event-ticket-booking-system/actions/runs/49122827309)  
**Tested commit:** `b5139577febc70209f40c8696cad1bd7f297ff71` (the head commit of PR #2, subsequently merged into `main` as `53674762e2d8937470b4f4f8c3b9c1e4c8849fe2))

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
<summary>Backend test suite: 231 passed, 0 failed</summary>

```text
======================= 231 passed, 6 warnings in 9.13s ========================
```

</details>

- **Passed:** 231
- **Failed:** 0
- **Skipped:** 0
- **Warnings:** 6
- **Test duration:** 9.13 seconds

The workflow completed successfully, including dependency installation, PostgreSQL initialization, database migrations, and the test-suite step.

## Concurrency scenarios covered

The PostgreSQL integration suite includes real concurrent HTTP requests against PostgreSQL:

1. **Last-seat booking:** two users concurrently request the final available seat. The test expects one `201 Created`, one `409 Conflict`, zero remaining seats, and exactly one confirmed booking/ticket.
2. **Duplicate cancellation:** two requests concurrently cancel the same booking. The test expects one `200 OK`, one `409 Conflict`, and the original ticket count to be restored exactly once.

These tests use unique records and remove the records they create. They run only when `DATABASE_URL` is configured; the Backend CI workflow supplies a PostgreSQL 16 database.

## Warnings

The run completed successfully with six warnings. The pytest warning summary includes Starlette deprecation notices concerning the TestClient/httpx integration and the deprecated HTTP 422 status constant. The workflow also emitted runner/tooling deprecation notices. These warnings did not cause test failures, but should be reviewed during dependency and CI maintenance.

## Frontend checks

Frontend verification is performed separately by the [Frontend CI workflow](https://github.com/remsins/event-ticket-booking-system/actions/workflows/frontend-checks.yml). It runs the TypeScript check and production Vite build. This report records the backend PostgreSQL test run only; it does not claim a frontend test count.
