# EVENTRA Backend Development

## Start PostgreSQL

From the repository root:

```bash
cp backend/.env.example backend/.env
docker compose up -d db
```

The database is exposed on `localhost:5432` and persisted in the `postgres_data` Docker volume. The example database credentials are for local development only.

Before running the API, replace the `JWT_SECRET_KEY` placeholder in `backend/.env` with a randomly generated secret:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The signing secret must contain at least 32 UTF-8 bytes. Do not commit your real `.env` file or share the secret. Access tokens expire after 30 minutes by default; configure `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` to change that lifetime.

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

## Authentication API

### Register

```http
POST /api/auth/register
Content-Type: application/json
```

```json
{
  "email": "user@example.com",
  "password": "a-secure-password"
}
```

The email address is validated and normalized to lowercase. Passwords must contain between 8 and 128 characters and are stored as Argon2id hashes. The endpoint creates standard user accounts only; caller-supplied extra fields such as `role` are rejected.

Responses:
- `201 Created`: account created; returns the user ID, email, role, and creation timestamp.
- `409 Conflict`: an account with that email already exists.
- `422 Unprocessable Entity`: request validation failed.

Password values and password hashes are never included in the response.

### Login

```http
POST /api/auth/login
Content-Type: application/json
```

```json
{
  "email": "user@example.com",
  "password": "a-secure-password"
}
```

A successful login returns a signed HS256 bearer access token:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 1800
}
```

The token contains the user's ID as its subject, their role, issue time, and expiration time. The signing key is read from `JWT_SECRET_KEY`; the algorithm is fixed to HS256. Invalid email/password combinations return the same `401 Unauthorized` response. Tokens are valid for 30 minutes by default.

Protected route handlers can declare `current_user: User = Depends(get_current_user)`. The dependency requires a Bearer token, verifies its signature and expiry, and loads the account from the database. A token is rejected if its account no longer exists or its role no longer matches the stored account role.

Administrator-only route handlers can declare `current_admin: User = Depends(get_current_admin_user)`. The dependency builds on `get_current_user` and returns `403 Forbidden` for an authenticated user whose database role is not `admin`. Missing or invalid credentials continue to return `401 Unauthorized`.

### List Upcoming Events

```http
GET /api/events?skip=0&limit=20
Authorization: Bearer <access-token>
```

This endpoint is available to any authenticated user, including administrators. It returns events whose start time is still in the future, ordered by start time from soonest to latest.

Pagination uses:
- `skip`: number of upcoming events to skip; defaults to `0` and cannot be negative.
- `limit`: maximum number of events to return; defaults to `20` and must be between `1` and `100`.

The response is an array of event objects. An empty array is returned when no upcoming events match the request.

Responses:
- `200 OK`: upcoming events returned.
- `401 Unauthorized`: missing or invalid access token.
- `422 Unprocessable Entity`: invalid pagination values.

### Search Upcoming Events

```http
GET /api/events/search?name=music&venue=central&category=concert&skip=0&limit=20
Authorization: Bearer <access-token>
```

The endpoint is available to any authenticated user. It searches upcoming events and returns matches ordered by start time, earliest first. All filters are optional and can be combined:

- `name`: case-insensitive partial match against the event name.
- `venue`: case-insensitive partial match against the venue.
- `category`: case-insensitive exact match against the event category.
- `start_date`: inclusive lower bound for the event start time. Supply an ISO 8601 datetime with a timezone.
- `end_date`: inclusive upper bound for the event start time. Supply an ISO 8601 datetime with a timezone.
- `min_price`: inclusive minimum ticket price; must be non-negative and have at most two decimal places.
- `max_price`: inclusive maximum ticket price; must be non-negative and have at most two decimal places.
- `skip`: number of matching events to skip; defaults to `0` and cannot be negative.
- `limit`: maximum number of matching events to return; defaults to `20` and must be between `1` and `100`.

The start date cannot be later than the end date, and the minimum price cannot exceed the maximum price. The endpoint returns an empty array when no upcoming events match.

Responses:
- `200 OK`: matching upcoming events returned.
- `401 Unauthorized`: missing or invalid access token.
- `422 Unprocessable Entity`: invalid filter or pagination values.

### Admin Sales Summary

```http
GET /api/events/admin/sales-summary
Authorization: Bearer <admin-access-token>
```

Returns event-level booking totals and aggregate sales metrics for administrators. The summary includes all events, including past events and events without bookings. Only confirmed bookings contribute to tickets sold and revenue; cancelled bookings are counted separately and excluded from sales totals. Revenue uses each booking's stored total-price snapshot.

Responses:
- `200 OK`: aggregate and per-event sales summary returned.
- `401 Unauthorized`: missing or invalid access token.
- `403 Forbidden`: authenticated account is not an administrator.

### Update an Event (Admin Only)

```http
PUT /api/events/{event_id}
Authorization: Bearer <admin-access-token>
Content-Type: application/json
```

The endpoint replaces the event's complete set of details. Send all event fields using the same request format and validation rules as event creation. The event code is normalized to uppercase and must remain unique across all events; keeping the event's existing code is allowed. The event's ID and original creation timestamp are preserved.

Responses:
- `200 OK`: event updated and returned.
- `401 Unauthorized`: missing or invalid access token.
- `403 Forbidden`: authenticated account is not an administrator.
- `404 Not Found`: no event exists with the requested ID.
- `409 Conflict`: another event already uses the submitted event code.
- `422 Unprocessable Entity`: incomplete or invalid event details.

### Delete an Event (Admin Only)

```http
DELETE /api/events/{event_id}
Authorization: Bearer <admin-access-token>
```

The endpoint permanently removes the event with the supplied ID. Only authenticated administrators can delete events. A successful deletion returns an empty response body.

Responses:
- `204 No Content`: event deleted successfully.
- `401 Unauthorized`: missing or invalid access token.
- `403 Forbidden`: authenticated account is not an administrator.
- `404 Not Found`: no event exists with the requested ID.
- `409 Conflict`: the event already has booking history and cannot be deleted.
- `422 Unprocessable Entity`: event ID is not a valid integer.

### Admin Booking Register

```http
GET /api/bookings/admin?booking_status=confirmed&event_id=1&skip=0&limit=10
Authorization: Bearer <admin-access-token>
```

Returns a newest-first, paginated booking register with attendee email, event details, ticket quantity, saved booking total, booking timestamp and status. Optional filters are:
- `booking_status`: `confirmed` or `cancelled`.
- `event_id`: a positive event ID.
- `skip` and `limit`: pagination controls; limit must be between 1 and 100.

The endpoint is restricted to administrators.

Responses:
- `200 OK`: booking page and total matching count returned.
- `401 Unauthorized`: missing or invalid access token.
- `403 Forbidden`: authenticated account is not an administrator.
- `422 Unprocessable Entity`: invalid filter or pagination values.

### Cancel a Booking

```http
POST /api/bookings/{booking_id}/cancel
Authorization: Bearer <access-token>
```

Only the user who created the booking can cancel it, and cancellation is allowed only before the associated event starts. A successful cancellation changes the booking status to `cancelled` without deleting the booking record, then restores the booking's ticket count to the event's available seats in the same database transaction.

A booking can only be cancelled once. Repeated cancellation attempts are rejected and do not restore additional seats.

Responses:
- `200 OK`: booking cancelled; updated booking returned.
- `401 Unauthorized`: missing or invalid access token.
- `403 Forbidden`: booking belongs to another user.
- `404 Not Found`: booking or associated event does not exist.
- `409 Conflict`: booking is already cancelled or the event has started.
- `422 Unprocessable Entity`: booking ID is not a valid integer.

### View My Bookings

```http
GET /api/bookings/me
Authorization: Bearer <access-token>
```

Returns the authenticated user's booking history, including both `confirmed` and `cancelled` bookings. Results are ordered by booking timestamp from newest to oldest. Users can only retrieve bookings associated with their own account; administrators receive their own booking history as well.

Each result includes the booking ID, user ID, event ID, ticket count, total price captured at booking time, booking timestamp, and status. An account with no bookings receives an empty array.

Responses:
- `200 OK`: booking history returned.
- `401 Unauthorized`: missing or invalid access token.

### Book Tickets

```http
POST /api/events/{event_id}/book
Authorization: Bearer <access-token>
Content-Type: application/json
```

Request body:

```json
{
  "tickets": 2
}
```

Any authenticated user can book tickets, including an administrator. The ticket count must be a positive whole number. The event must not have started, and enough seats must be available.

A successful booking creates a `confirmed` booking record containing the user, event, ticket count, booking timestamp, and total price calculated using the event's ticket price at the time of booking. The corresponding available seat count is decreased in the same database transaction. The event inventory row is locked while the booking is processed so concurrent booking requests cannot reserve the same remaining seats.

Responses:
- `201 Created`: booking created and returned.
- `401 Unauthorized`: missing or invalid access token.
- `404 Not Found`: no event exists with the requested ID.
- `409 Conflict`: event has already started or does not have enough seats.
- `422 Unprocessable Entity`: ticket count is missing or is not a positive whole number.

### Add Seats to an Event (Admin Only)

```http
POST /api/events/{event_id}/add-seats
Authorization: Bearer <admin-access-token>
Content-Type: application/json
```

Request body:

```json
{
  "seats": 50
}
```

The `seats` value must be a positive whole number. The endpoint atomically increases the event's existing `seats_available` value by the requested amount and returns the updated event.

Responses:
- `200 OK`: seats added; updated event returned.
- `401 Unauthorized`: missing or invalid access token.
- `403 Forbidden`: authenticated account is not an administrator.
- `404 Not Found`: no event exists with the requested ID.
- `422 Unprocessable Entity`: seat count is missing or is not a positive integer.

### Create an Event (Admin Only)

```http
POST /api/events
Authorization: Bearer <admin-access-token>
Content-Type: application/json
```

```json
{
  "event_code": "MUS-2027",
  "name": "Summer Music Festival",
  "venue": "Central Arena",
  "category": "concert",
  "starts_at": "2027-05-10T18:00:00+05:30",
  "ticket_price": "499.50",
  "seats_available": 120
}
```

The event code is trimmed and converted to uppercase before being stored. It must be unique, including case-insensitive duplicates. Event start times must include a timezone and are normalized to UTC. Ticket prices use decimal precision with at most two fractional digits; ticket prices and available seat counts cannot be negative.

Responses:
- `201 Created`: event created and returned.
- `401 Unauthorized`: missing or invalid access token.
- `403 Forbidden`: authenticated account is not an administrator.
- `409 Conflict`: event code already exists.
- `422 Unprocessable Entity`: invalid event details.

## Database Migrations

Alembic configuration lives in `alembic.ini`, and migration scripts live in `migrations/`. The migration environment uses the shared SQLAlchemy model metadata and reads `DATABASE_URL` from the environment.

The initial migration, `a7c13f4e9b20_create_users_table.py`, creates the `users` table. The next migration, `b2f49c8d1e73_create_events_table.py`, creates the `events` table. The third migration, `c4d8e2f1a9b7_create_bookings_table.py`, creates the `bookings` table with references to users and events. Apply the current schema from the `backend/` directory with:

```bash
alembic upgrade head
```

After adding or changing SQLAlchemy models, generate a new revision and apply it:

```bash
alembic revision --autogenerate -m "describe schema change"
alembic upgrade head
```

To roll back the most recent migration:

```bash
alembic downgrade -1
```

Review every autogenerated migration before applying it.

## Stop PostgreSQL

From the repository root:

```bash
docker compose down
```

To also remove the local database volume, use `docker compose down -v`. This permanently deletes the local database data.
