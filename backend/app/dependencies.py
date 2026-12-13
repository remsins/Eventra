from collections.abc import Generator

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.models import User
from app.tokens import decode_access_token


bearer_scheme = HTTPBearer(auto_error=False)


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """Provide one database session per request and always close it."""
    session_factory = getattr(request.app.state, "session_factory", None)

    if session_factory is None:
        raise RuntimeError("Database session_factory is not configured")

    with session_factory() as session:
        yield session


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_db_session),
) -> User:
    """Resolve the active user from a valid bearer token."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    token_payload = decode_access_token(credentials.credentials)
    if token_payload is None:
        raise unauthorized

    user = session.get(User, int(token_payload["sub"]))
    if user is None or user.role != token_payload["role"]:
        raise unauthorized

    return user


def get_current_admin_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require the authenticated user to have the administrator role."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )

    return current_user
