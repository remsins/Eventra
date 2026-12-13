from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REVISION_PATH = (
    BACKEND_ROOT
    / "migrations"
    / "versions"
    / "a7c13f4e9b20_create_users_table.py"
)


def load_user_revision():
    spec = spec_from_file_location("user_table_revision", REVISION_PATH)
    assert spec is not None
    assert spec.loader is not None

    revision = module_from_spec(spec)
    spec.loader.exec_module(revision)
    return revision


def run_revision(connection, migration_function):
    migration_context = MigrationContext.configure(connection)

    with Operations.context(migration_context):
        migration_function()


def test_upgrade_creates_users_table_with_required_constraints():
    revision = load_user_revision()
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        run_revision(connection, revision.upgrade)

        inspector = inspect(connection)
        assert "users" in inspector.get_table_names()

        columns = {
            column["name"]: column
            for column in inspector.get_columns("users")
        }
        assert set(columns) == {
            "id",
            "email",
            "password_hash",
            "role",
            "created_at",
        }
        assert columns["id"]["nullable"] is False
        assert columns["email"]["nullable"] is False
        assert columns["password_hash"]["nullable"] is False
        assert columns["role"]["nullable"] is False
        assert columns["created_at"]["nullable"] is False

        unique_constraints = inspector.get_unique_constraints("users")
        assert any(
            constraint["column_names"] == ["email"]
            for constraint in unique_constraints
        )

        check_constraints = inspector.get_check_constraints("users")
        assert any(
            constraint["name"] == "ck_users_role"
            for constraint in check_constraints
        )

    engine.dispose()


def test_downgrade_removes_users_table():
    revision = load_user_revision()
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        run_revision(connection, revision.upgrade)
        run_revision(connection, revision.downgrade)

        assert "users" not in inspect(connection).get_table_names()

    engine.dispose()
