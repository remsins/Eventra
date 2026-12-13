from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError


_password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Return an Argon2id hash suitable for storage in the users table."""
    return _password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    """Check a password against its stored hash without exposing hash errors."""
    try:
        return _password_hasher.verify(password, stored_hash)
    except (HashVerificationError, UnknownHashError):
        return False
