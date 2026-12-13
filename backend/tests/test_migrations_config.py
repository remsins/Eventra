from configparser import ConfigParser
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]


def test_alembic_config_points_to_migrations_directory():
    config = ConfigParser()
    config.read(BACKEND_ROOT / "alembic.ini")

    assert config["alembic"]["script_location"] == "migrations"
    assert (BACKEND_ROOT / "migrations" / "env.py").is_file()
    assert (BACKEND_ROOT / "migrations" / "versions").is_dir()


def test_alembic_config_does_not_hardcode_database_credentials():
    config = ConfigParser()
    config.read(BACKEND_ROOT / "alembic.ini")

    assert config["alembic"]["sqlalchemy.url"] == ""
