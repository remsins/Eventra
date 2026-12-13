from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import DateTime, Numeric, create_engine, inspect


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REVISION_PATH = (
    BACKEND_ROOT
    / "migrations"
    / "versions"
    / "c4d8e2f1a9b7_create_bookings_table.py"
)


def load_booking_revision():
    spec = spec_from_file_location("booking_table_revision", REVISION_PATH)
    assert spec is not None
    assert spec.loader is not None

    revision = module_from_spec(spec)
    spec.loader.exec_module(revision)
    return revision


def run_revision(connection, migration_function):
    migration_context = MigrationContext.configure(connection)

    with Operations.context(migration_context):
        migration_function()


def test_booking_migration_follows_events_migration():
    revision = load_booking_revision()

    assert revision.revision == "c4d8e2f1a9b7"
    assert revision.down_revision == "b2f49c8d1e73"


def test_upgrade_creates_bookings_table_with_fields_and_constraints():
    revision = load_booking_revision()
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        run_revision(connection, revision.upgrade)

        inspector = inspect(connection)
        assert "bookings" in inspector.get_table_names()

        columns = {
            column["name"]: column
            for column in inspector.get_columns("bookings")
        }
        assert set(columns) == {
            "id",
            "user_id",
            "event_id",
            "tickets",
            "total_price",
            "booked_at",
            "status",
        }

        for column_name in columns:
            assert columns[column_name]["nullable"] is False

        assert isinstance(columns["booked_at"]["type"], DateTime)
        assert isinstance(columns["total_price"]["type"], Numeric)
        assert columns["total_price"]["type"].precision == 10
        assert columns["total_price"]["type"].scale == 2
        assert columns["booked_at"]["default"] is not None
        assert columns["status"]["default"] == "'confirmed'"

        foreign_keys = {
            (foreign_key["constrained_columns"][0],
             foreign_key["referred_table"],
             foreign_key["referred_columns"][0],
             foreign_key["options"].get("ondelete"))
            for foreign_key in inspector.get_foreign_keys("bookings")
        }
        assert (
            "user_id",
            "users",
            "id",
            "RESTRICT",
        ) in foreign_keys
        assert (
            "event_id",
            "events",
            "id",
            "RESTRICT",
        ) in foreign_keys

        indexes = {
            index["name"]: index["column_names"]
            for index in inspector.get_indexes("bookings")
        }
        assert indexes["ix_bookings_user_id"] == ["user_id"]
        assert indexes["ix_bookings_event_id"] == ["event_id"]

        check_constraints = {
            constraint["name"]: constraint["sqltext"]
            for constraint in inspector.get_check_constraints("bookings")
        }
        assert "tickets >= 1" in check_constraints["ck_bookings_tickets_positive"]
        assert "total_price >= 0" in check_constraints[
            "ck_bookings_total_price_non_negative"
        ]
        assert "confirmed" in check_constraints["ck_bookings_status"]
        assert "cancelled" in check_constraints["ck_bookings_status"]

    engine.dispose()


def test_downgrade_removes_bookings_table():
    revision = load_booking_revision()
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        run_revision(connection, revision.upgrade)
        run_revision(connection, revision.downgrade)

        assert "bookings" not in inspect(connection).get_table_names()

    engine.dispose()
