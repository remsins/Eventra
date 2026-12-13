from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db_session
from app.models import User
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserPasswordChangeRequest,
    UserRegistrationRequest,
    UserResponse,
)
from app.security import hash_password, verify_password
from app.tokens import create_access_token, get_access_token_expire_minutes


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    registration: UserRegistrationRequest,
    session: Session = Depends(get_db_session),
) -> User:
    """Create a standard user account with a securely hashed password."""
    email = str(registration.email)

    existing_user = session.scalar(
        select(User).where(func.lower(User.email) == email)
    )
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        password_hash=hash_password(registration.password),
    )
    session.add(user)

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None

    session.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login_user(
    credentials: UserLoginRequest,
    session: Session = Depends(get_db_session),
) -> TokenResponse:
    """Verify user credentials and issue a short-lived bearer access token."""
    user = session.scalar(
        select(User).where(func.lower(User.email) == str(credentials.email))
    )

    if user is None or not verify_password(
        credentials.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    expire_minutes = get_access_token_expire_minutes()
    access_token = create_access_token(
        subject=str(user.id),
        role=user.role,
        expires_delta=timedelta(minutes=expire_minutes),
    )

    return TokenResponse(
        access_token=access_token,
        expires_in=expire_minutes * 60,
    )


@router.get("/me", response_model=UserResponse)
def get_current_user_profile(
    current_user: User = Depends(get_current_user),
) -> User:
    """Return the authenticated account's public profile and current role."""
    return current_user



@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_current_user_password(
    password_data: UserPasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> None:
    """Change the authenticated user's password after verifying the current one."""
    if not verify_password(
        password_data.current_password,
        current_user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    if verify_password(password_data.new_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password.",
        )

    current_user.password_hash = hash_password(password_data.new_password)
    session.commit()
