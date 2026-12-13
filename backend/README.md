# Backend Development

## Start PostgreSQL

From the repository root:

```bash
cp backend/.env.example backend/.env
docker compose up -d db
```

The database is exposed on `localhost:5432` and persisted in the `postgres_data` Docker volume. The example credentials are for local development only.

## Install Dependencies and Run Tests

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
set -a
source .env
set +a
pytest -v
```

The PostgreSQL integration test executes `SELECT 1` against the configured database. It is skipped when `DATABASE_URL` is not set.

## Stop PostgreSQL

From the repository root:

```bash
docker compose down
```

To also remove the local database volume, use `docker compose down -v`. This permanently deletes the local database data.
