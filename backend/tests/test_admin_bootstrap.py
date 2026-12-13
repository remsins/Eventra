import pytest

from scripts import create_admin


def test_prompt_email_normalizes_address(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: " Admin.User@Example.COM ")

    assert create_admin.prompt_email() == "admin.user@example.com"


def test_prompt_email_rejects_invalid_address(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "not-an-email")

    with pytest.raises(ValueError, match="Invalid email address"):
        create_admin.prompt_email()


def test_prompt_new_password_accepts_matching_valid_passwords(monkeypatch):
    values = iter(["safe-password-123", "safe-password-123"])
    monkeypatch.setattr(create_admin, "getpass", lambda _: next(values))

    assert create_admin.prompt_new_password() == "safe-password-123"


def test_prompt_new_password_rejects_mismatch(monkeypatch):
    values = iter(["safe-password-123", "different-password"])
    monkeypatch.setattr(create_admin, "getpass", lambda _: next(values))

    with pytest.raises(ValueError, match="do not match"):
        create_admin.prompt_new_password()


@pytest.mark.parametrize("password", ["short", "x" * 129])
def test_prompt_new_password_enforces_length(monkeypatch, password):
    values = iter([password, password])
    monkeypatch.setattr(create_admin, "getpass", lambda _: next(values))

    with pytest.raises(ValueError, match="between 8 and 128"):
        create_admin.prompt_new_password()
