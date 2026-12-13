import pytest

from app.security import hash_password, verify_password


@pytest.fixture
def stored_password_hash():
    return hash_password("correct-horse-battery-staple")


def test_hash_password_returns_argon2id_hash(stored_password_hash):
    assert stored_password_hash.startswith("$argon2id$")
    assert stored_password_hash != "correct-horse-battery-staple"


def test_hash_password_generates_a_unique_salt():
    first_hash = hash_password("same-password")
    second_hash = hash_password("same-password")

    assert first_hash != second_hash


def test_verify_password_accepts_the_correct_password(stored_password_hash):
    assert verify_password("correct-horse-battery-staple", stored_password_hash)


def test_verify_password_rejects_an_incorrect_password(stored_password_hash):
    assert not verify_password("incorrect-password", stored_password_hash)


@pytest.mark.parametrize(
    "stored_hash",
    [
        "not-a-password-hash",
        "$argon2id$v=19$m=65536,t=3,p=4$invalid-salt$invalid-digest",
    ],
)
def test_verify_password_rejects_malformed_hashes(stored_hash):
    assert not verify_password("any-password", stored_hash)
