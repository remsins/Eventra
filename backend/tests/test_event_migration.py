from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import CheckConstraint, create_engine, inspect


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REVISION_PATH = (
    BACKEND_ROOT
    / "migrations"
    / "versions"
    / "b2f49c8d1e73_create_events_table.py"
)


def load_event_revision():
    spec = spec_from_file_location("event_table_revision", REVISION_PATH)
    assert spec is not None
    assert spec.loader is not None

    revision = module_from_spec(spec)
    spec.loader.exec_module(revision)
    return revision


def run_revision(connection, migration_function):
    migration_context = MigrationContext.configure(connection)

    with Operations.context(migration_context):
        migration_function()


def test_event_migration_follows_users_migration():
    revision = load_event_revision()

    assert revision.revision == "b2f49c8d1e73"
    assert revision.down_revision == "a7c13f4e9b20"


def test_upgrade_creates_events_table_with_required_fields_and_constraints():
    revision = load_event_revision()
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        run_revision(connection, revision.upgrade)

        inspector = inspect(connection)
        assert "events" in inspector.get_table_names()

        columns = {
            column["name"]: column
            for column in inspector.get_columns("events")
        }
        assert set(columns) == {
            "id",
            "event_code",
            "name",
            "venue",
            "category",
            "starts_at",
            "ticket_price",
            "seats_available",
            "created_at",
        }

        for column_name in (
            "id",
            "event_code",
            "name",
            "venue",
            "category",
            "starts_at",
            "ticket_price",
            "seats_available",
            "created_at",
        ):
            assert columns[column_name]["nullable"] is False

        assert columns["starts_at"]["type"].timezone is True
        assert columns["ticket_price"]["type"].precision == 10
        assert columns["ticket_price"]["type"].scale == 2

        unique_constraints = inspector.get_unique_constraints("events")
        assert any(
            constraint["column_names"] == ["event_code"]
            for constraint in unique_constraints
        )

        check_constraints = inspector.get_check_constraints("events")
        check_names = {constraint["name"] for constraint in check_constraints}
        assert "ck_events_ticket_price_non_negative" in check_names
        assert "ck_events_seats_available_non_negative" in check_names

        created_at_default = columns["created_at"]["default"]
        assert created_at_default is not None

    engine.dispose()


def test_downgrade_removes_events_table():
    revision = load_event_revision()
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        run_revision(connection, revision.upgrade)
        run_revision(connection, revision.downgrade)

        assert "events" not in inspect(connection).get_table_names()

    engine.dispose()
