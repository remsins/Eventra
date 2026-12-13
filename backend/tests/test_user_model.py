from sqlalchemy import CheckConstraint

from app.models import Base, User


def test_user_model_registers_users_table():
    assert User.__tablename__ == "users"
    assert User.__table__.metadata is Base.metadata


def test_user_model_has_required_identity_and_authentication_fields():
    columns = User.__table__.columns

    assert columns["id"].primary_key
    assert columns["email"].unique
    assert columns["email"].nullable is False
    assert columns["password_hash"].nullable is False


def test_user_model_supports_user_and_admin_roles():
    role_constraint = next(
        constraint
        for constraint in User.__table__.constraints
        if isinstance(constraint, CheckConstraint)
        and constraint.name == "ck_users_role"
    )

    assert "user" in str(role_constraint.sqltext)
    assert "admin" in str(role_constraint.sqltext)
    assert User.__table__.columns["role"].default.arg == "user"


def test_user_model_tracks_creation_time():
    assert User.__table__.columns["created_at"].nullable is False
    assert User.__table__.columns["created_at"].server_default is not None
