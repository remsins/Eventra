from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.models import Base, Event, User
from app.routers.events import router as events_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


@pytest.fixture
def event_search_client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", JWT_SECRET)

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    with session_factory() as session:
        regular_user = User(
            email="event.search.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="event.search.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        session.add_all([regular_user, admin_user])
        session.commit()
        session.refresh(regular_user)
        session.refresh(admin_user)
        regular_user_id = regular_user.id
        admin_user_id = admin_user.id

    test_app = FastAPI()
    test_app.include_router(events_router)

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield client, session_factory, regular_user_id, admin_user_id

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth_headers(user_id: int, role: str = "user") -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role=role)
    return {"Authorization": f"Bearer {token}"}


def seed_event(
    session_factory,
    event_code: str,
    *,
    name: str,
    venue: str,
    category: str,
    starts_at: datetime,
    ticket_price: str,
) -> Event:
    with session_factory() as session:
        event = Event(
            event_code=event_code,
            name=name,
            venue=venue,
            category=category,
            starts_at=starts_at,
            ticket_price=Decimal(ticket_price),
            seats_available=50,
        )
        session.add(event)
        session.commit()
        session.refresh(event)
        return event


def add_search_sample_events(session_factory):
    now = datetime.now(timezone.utc)
    seed_event(
        session_factory,
        "MUSIC-SEARCH",
        name="Indie Music Night",
        venue="Central Arena",
        category="concert",
        starts_at=now + timedelta(days=2),
        ticket_price="500.00",
    )
    seed_event(
        session_factory,
        "TECH-SEARCH",
        name="Technology Summit",
        venue="North Convention Center",
        category="conference",
        starts_at=now + timedelta(days=4),
        ticket_price="1200.00",
    )
    seed_event(
        session_factory,
        "SPORT-SEARCH",
        name="City Football Finals",
        venue="Central Stadium",
        category="sports",
        starts_at=now + timedelta(days=6),
        ticket_price="750.00",
    )
    seed_event(
        session_factory,
        "PAST-SEARCH",
        name="Past Music Night",
        venue="Central Arena",
        category="concert",
        starts_at=now - timedelta(days=2),
        ticket_price="300.00",
    )


def test_search_events_requires_authentication(event_search_client):
    client, _, _, _ = event_search_client

    response = client.get("/api/events/search")

    assert response.status_code == 401


def test_search_events_returns_upcoming_events_when_no_filters_are_given(
    event_search_client,
):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/search",
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "MUSIC-SEARCH",
        "TECH-SEARCH",
        "SPORT-SEARCH",
    ]


def test_search_events_filters_name_case_insensitively(event_search_client):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/search",
        params={"name": "mUsIc"},
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "MUSIC-SEARCH"
    ]


def test_search_events_filters_venue_case_insensitively(event_search_client):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/search",
        params={"venue": "central"},
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "MUSIC-SEARCH",
        "SPORT-SEARCH",
    ]


def test_search_events_filters_category_case_insensitively(event_search_client):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/search",
        params={"category": "CONCERT"},
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "MUSIC-SEARCH"
    ]


def test_search_events_filters_inclusive_date_range(event_search_client):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)
    now = datetime.now(timezone.utc)

    response = client.get(
        "/api/events/search",
        params={
            "start_date": (now + timedelta(days=3)).isoformat(),
            "end_date": (now + timedelta(days=5)).isoformat(),
        },
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "TECH-SEARCH"
    ]


def test_search_events_filters_inclusive_price_range(event_search_client):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/search",
        params={"min_price": "500.00", "max_price": "750.00"},
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "MUSIC-SEARCH",
        "SPORT-SEARCH",
    ]


def test_search_events_combines_multiple_filters_and_pagination(
    event_search_client,
):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/search",
        params={
            "venue": "central",
            "min_price": "400.00",
            "max_price": "800.00",
            "skip": 1,
            "limit": 1,
        },
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "SPORT-SEARCH"
    ]


def test_search_events_returns_empty_list_when_nothing_matches(
    event_search_client,
):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/search",
        params={"name": "nonexistent"},
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "params",
    [
        {"start_date": "2027-05-10T10:00:00"},
        {"end_date": "2027-05-10T10:00:00"},
        {
            "start_date": "2027-05-12T10:00:00+00:00",
            "end_date": "2027-05-10T10:00:00+00:00",
        },
        {"min_price": "-1"},
        {"min_price": "10.999"},
        {"min_price": "100", "max_price": "50"},
        {"skip": "-1"},
        {"limit": "0"},
        {"limit": "101"},
    ],
)
def test_search_events_rejects_invalid_filters(event_search_client, params):
    client, _, regular_user_id, _ = event_search_client

    response = client.get(
        "/api/events/search",
        params=params,
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 422



def test_browse_events_requires_authentication(event_search_client):
    client, _, _, _ = event_search_client

    response = client.get("/api/events/browse")

    assert response.status_code == 401


def test_browse_events_returns_total_and_requested_page(event_search_client):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    first_page = client.get(
        "/api/events/browse",
        params={"limit": 2, "sort_by": "price", "sort_order": "asc"},
        headers=auth_headers(regular_user_id),
    )
    second_page = client.get(
        "/api/events/browse",
        params={"skip": 2, "limit": 2, "sort_by": "price", "sort_order": "asc"},
        headers=auth_headers(regular_user_id),
    )

    assert first_page.status_code == 200
    assert first_page.json()["total"] == 3
    assert first_page.json()["skip"] == 0
    assert first_page.json()["limit"] == 2
    assert [item["event_code"] for item in first_page.json()["items"]] == [
        "MUSIC-SEARCH",
        "SPORT-SEARCH",
    ]

    assert second_page.status_code == 200
    assert second_page.json()["total"] == 3
    assert [item["event_code"] for item in second_page.json()["items"]] == [
        "TECH-SEARCH"
    ]


def test_browse_events_sorts_names_descending(event_search_client):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/browse",
        params={"sort_by": "name", "sort_order": "desc"},
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()["items"]] == [
        "TECH-SEARCH",
        "MUSIC-SEARCH",
        "SPORT-SEARCH",
    ]


def test_browse_events_applies_filters_before_counting(event_search_client):
    client, session_factory, regular_user_id, _ = event_search_client
    add_search_sample_events(session_factory)

    response = client.get(
        "/api/events/browse",
        params={"venue": "central", "min_price": "400", "max_price": "800"},
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert [item["event_code"] for item in response.json()["items"]] == [
        "MUSIC-SEARCH",
        "SPORT-SEARCH",
    ]


@pytest.mark.parametrize(
    "params",
    [
        {"sort_by": "venue"},
        {"sort_order": "sideways"},
        {"skip": "-1"},
        {"limit": "0"},
        {"limit": "101"},
        {"min_price": "100", "max_price": "50"},
    ],
)
def test_browse_events_rejects_invalid_pagination_or_sort_options(
    event_search_client, params
):
    client, _, regular_user_id, _ = event_search_client

    response = client.get(
        "/api/events/browse",
        params=params,
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 422
