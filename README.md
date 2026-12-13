# Event Ticket Booking System

A full-stack event discovery and ticket booking application built with React, TypeScript, FastAPI, and PostgreSQL. It supports authenticated ticket bookings, cancellation, printable booking tickets, and an administrator workspace for event and booking management.

![Backend CI](https://github.com/remsins/event-ticket-booking-system/actions/workflows/backend-tests.yml/badge.svg?branch=main)
![Frontend CI](https://github.com/remsins/event-ticket-booking-system/actions/workflows/frontend-checks.yml/badge.svg?branch=main)

## Features

### Customer experience
- Register and sign in with email and password.
- Browse upcoming events and view event details.
- Search and filter by event name, venue, category, date range, and ticket price.
- Book one or more tickets, subject to available inventory.
- View confirmed and cancelled bookings in booking history.
- Cancel an eligible booking before its event starts.
- View and print a ticket for a confirmed booking.
- View account details and change the account password.

### Administration
- Create, update, and delete events, subject to booking-history restrictions.
- Add seats to an existing event.
- View sales totals and event-level sales summaries.
- Browse a paginated booking register with status and event filters.

### Inventory correctness
PostgreSQL is the source of truth for ticket inventory. Booking operations lock the relevant event row and commit the inventory decrement and booking record in one transaction. Cancellation locks the booking and event rows, changes the booking status, and restores its seats in one transaction.

The PostgreSQL integration tests exercise concurrent requests for the final available seat and simultaneous cancellation attempts. They verify that the inventory is neither oversold nor restored twice.

## Technology stack

| Area | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy |
| Database | PostgreSQL 16 |
| Schema migrations | Alembic |
| Authentication | JWT bearer tokens, Argon2id password hashing |
| Testing | pytest, FastAPI TestClient, PostgreSQL integration tests |
| CI | GitHub Actions |

## Architecture

The application is organized as a modular monolith:

- **Frontend:** a React single-page application. API calls are centralized in the frontend library modules.
- **Backend API:** FastAPI routers handle authentication, events, and bookings.
- **Business rules and persistence:** SQLAlchemy models and request-scoped database sessions.
- **Database:** PostgreSQL stores users, events, and bookings. Alembic manages schema changes.

The local Vite development server proxies `/api` requests to the backend at `http://127.0.0.1:8000`.

## Prerequisites

Install the following before starting:

- Git
- Docker Engine and Docker Compose plugin
- Python 3.11 or newer
- Node.js 22.12.0 or newer, with npm

## Run locally

The commands below assume a Linux/macOS shell and that Docker is running.

### 1. Clone the repository

```bash
git clone https://github.com/remsins/event-ticket-booking-system.git
cd event-ticket-booking-system
```

### 2. Start PostgreSQL

From the repository root:

```bash
docker compose up -d db
docker compose ps
```

The database is available on `localhost:5432`. Local development credentials are defined in `docker-compose.yml`; they are for local use only. The database is persisted in the `postgres_data` Docker volume.

### 3. Configure the backend

Create the local environment file:

```bash
cp backend/.env.example backend/.env
```

Generate a signing secret:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Edit `backend/.env` and replace the `JWT_SECRET_KEY` placeholder with the generated value. Keep `backend/.env` private; it is excluded from Git.

The example file also defines:
- `DATABASE_URL`: PostgreSQL connection string.
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`: token lifetime (30 minutes by default).
- `CORS_ALLOWED_ORIGINS`: allowed browser origins (Vite defaults to `http://localhost:5173`).

### 4. Install backend dependencies and migrate the database

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

set -a
source .env
set +a

alembic upgrade head
```

### 5. Start the backend API

Keep the backend virtual environment active:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Useful backend URLs:
- API health check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- Interactive API documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- OpenAPI schema: [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

### 6. Install frontend dependencies and start Vite

Open a second terminal at the repository root:

```bash
cd event-ticket-booking-system/frontend
npm install
npm run dev
```

Open the local URL printed by Vite (normally [http://localhost:5173](http://localhost:5173)). The Vite development proxy forwards API requests to the backend.

For a production build:

```bash
npm run typecheck
npm run build
npm run preview
```

### 7. Stop local services

Stop the frontend and backend with `Ctrl+C`. Stop PostgreSQL from the repository root:

```bash
docker compose down
```

To delete the local database volume as well:

```bash
docker compose down -v
```

**Warning:** `docker compose down -v` permanently removes the local PostgreSQL data.

## Environment variables

| Variable | Purpose | Example/default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection URL | `postgresql+psycopg://postgres:postgres@localhost:5432/event_booking` |
| `JWT_SECRET_KEY` | Secret used to sign access tokens | Generate a private random value of at least 32 bytes |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | JWT access-token lifetime | `30` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173` |
| `VITE_API_BASE_URL` | Optional frontend API base URL | Empty by default; Vite proxies `/api` locally |

Do not commit real secrets, passwords, or production database credentials.

## Administrator bootstrap

Public registration always creates a standard user. To provision an administrator for a local or self-hosted installation, run the interactive bootstrap command from the `backend/` directory after configuring `backend/.env` and applying migrations:

```bash
python -m scripts.create_admin
```

The command prompts for an email. It creates a new administrator with a hidden, confirmed password, or asks for confirmation before promoting an existing account. Promoting an existing account does not change its password. No default administrator credentials or public self-service role escalation endpoint are provided.

Run this only against the database you intend to administer. Keep the database credentials and administrator password private.

## Run tests

### Backend unit and integration suite

From the repository root:

```bash
cd backend
source .venv/bin/activate
set -a
source .env
set +a
pytest -v
```

The PostgreSQL integration tests require `DATABASE_URL`. They are skipped when it is not configured. With the local environment configured as above, they run against the local PostgreSQL database.

The concurrency tests create uniquely named records and remove those records after execution. Run the suite against a dedicated development/test database, not a production database.

### Frontend checks

From the repository root:

```bash
cd frontend
npm install
npm run typecheck
npm run build
```

### Test report

The most recent recorded PostgreSQL-backed backend test run is documented in [docs/test-report.md](docs/test-report.md). It covers 237 passing tests, including the concurrent last-seat booking and duplicate-cancellation scenarios.

## Continuous integration

GitHub Actions runs:
- Backend tests against PostgreSQL 16, including Alembic migrations and the pytest suite.
- Frontend TypeScript checking and a production Vite build.

The workflow definitions are in `.github/workflows/`.

## API overview

The backend also exposes interactive OpenAPI documentation at `/docs` when running locally.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/auth/register` | Register a standard user |
| `POST` | `/api/auth/login` | Obtain a bearer access token |
| `GET` | `/api/auth/me` | Get the current account |
| `POST` | `/api/auth/change-password` | Change the current password |
| `GET` | `/api/events` | List upcoming events |
| `GET` | `/api/events/search` | Search events |
| `GET` | `/api/events/browse` | Filter, sort, and paginate events |
| `POST` | `/api/events` | Create an event (admin) |
| `PUT` | `/api/events/{event_id}` | Update an event (admin) |
| `DELETE` | `/api/events/{event_id}` | Delete an event (admin; only without booking history) |
| `POST` | `/api/events/{event_id}/add-seats` | Increase available seats (admin) |
| `POST` | `/api/events/{event_id}/book` | Book tickets |
| `GET` | `/api/bookings/me` | Get the current user's booking history |
| `POST` | `/api/bookings/{booking_id}/cancel` | Cancel an eligible booking |
| `GET` | `/api/bookings/{booking_id}/ticket` | Get a confirmed booking ticket |
| `GET` | `/api/bookings/admin` | List bookings (admin) |
| `GET` | `/api/events/admin/sales-summary` | Get sales overview (admin) |

All endpoints except health and registration/login require a valid bearer token unless otherwise specified. Administrator endpoints also verify the account's role against the database.

## Project structure

```text
.
├── .github/
│   └── workflows/          # Backend and frontend CI
├── backend/
│   ├── app/
│   │   ├── models/         # SQLAlchemy models
│   │   ├── routers/        # Authentication, events, bookings
│   │   └── schemas/        # API request/response schemas
│   ├── migrations/         # Alembic revisions
│   ├── tests/              # Backend tests
│   ├── .env.example
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   └── lib/            # API clients
│   └── package.json
├── docs/                   # Project documentation and evidence
├── prompts/                # AI usage/conversation archive
└── docker-compose.yml      # Local PostgreSQL service
```

## My AI Usage

ChatGPT was used during requirements analysis, architectural planning, implementation discussions, debugging, test design, and documentation. AI-generated suggestions were treated as proposals and reviewed against the assessment requirements. Backend behavior is verified by the automated test suite and GitHub Actions; the frontend has a successful type-check and production-build CI run.

The original 130-page conversation export supplied for this project is archived as a redacted text transcript in [prompts/complete-conversation-history-redacted.md](prompts/complete-conversation-history-redacted.md). All 130 source page markers are retained in order. Private conversation URLs, local usernames/hostnames, local filesystem paths, and credential-like values were redacted. The transcript is an extracted text export; embedded page images are not reproduced. The later continuation chat used to finish the assignment is not part of the supplied 130-page export and must be exported and added separately if the submission requires every subsequent AI exchange.

## Submission evidence

- Automated backend test results: [docs/test-report.md](docs/test-report.md) (237 passed, 0 failed, against PostgreSQL 16).
- Application screenshots were captured through a browser-driven run of the real application and are committed under [`docs/screenshots/`](docs/screenshots/):
  - [Discover landing page](docs/screenshots/01-discover-landing.png)
  - [Event discovery](docs/screenshots/02-event-discovery.png)
  - [Event details](docs/screenshots/03-event-details.png)
  - [My bookings](docs/screenshots/04-my-bookings.png)
  - [Account settings](docs/screenshots/05-account-settings.png)
  - [Administrator dashboard](docs/screenshots/06-admin-dashboard.png)
- AI conversation material: the redacted 130-page source export is archived in [`prompts/complete-conversation-history-redacted.md`](prompts/complete-conversation-history-redacted.md). It does **not** include the later continuation chat used to complete the project; export and add that continuation separately if the submission requires every AI exchange.

No demo credentials, default administrator password, or production secrets are committed to this repository.
