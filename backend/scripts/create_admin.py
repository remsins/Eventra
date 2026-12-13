from getpass import getpass

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import (
    create_database_engine,
    create_session_factory,
    get_database_url,
)
from app.models import User
from app.security import hash_password


def prompt_email() -> str:
    """Prompt for and normalize an administrator email address."""
    raw_email = input("Administrator email: ").strip()
    try:
        return validate_email(
            raw_email,
            check_deliverability=False,
        ).normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid email address: {exc}") from exc


def prompt_new_password() -> str:
    """Read a new password without echoing it to the terminal."""
    password = getpass("New administrator password (8-128 characters): ")
    confirmation = getpass("Confirm administrator password: ")

    if password != confirmation:
        raise ValueError("The passwords do not match.")
    if not 8 <= len(password) <= 128:
        raise ValueError("Password must contain between 8 and 128 characters.")

    return password


def main() -> int:
    """Create an administrator or promote an existing account interactively."""
    try:
        email = prompt_email()
        database_url = get_database_url()
    except (ValueError, RuntimeError) as exc:
        print(f"Cannot continue: {exc}")
        return 1

    engine = create_database_engine(database_url)
    session_factory = create_session_factory(engine)

    try:
        with session_factory() as session:
            with session.begin():
                user = session.scalar(
                    select(User)
                    .where(User.email == email)
                    .with_for_update()
                )

                if user is not None and user.role == "admin":
                    print(f"{email} is already an administrator; no changes made.")
                    return 0

                if user is not None:
                    confirmation = input(
                        f"Promote existing account {email} to administrator? [y/N]: "
                    ).strip().lower()
                    if confirmation not in {"y", "yes"}:
                        print("Promotion cancelled; no changes made.")
                        return 0

                    user.role = "admin"
                    action = "promoted"
                else:
                    try:
                        password = prompt_new_password()
                    except ValueError as exc:
                        print(f"Cannot continue: {exc}")
                        return 1

                    session.add(
                        User(
                            email=email,
                            password_hash=hash_password(password),
                            role="admin",
                        )
                    )
                    action = "created"

        print(f"Administrator account {email} successfully {action}.")
        print("Sign in through the application using this email and password.")
        return 0

    except IntegrityError:
        print(
            "The account could not be created because another account with "
            "this email already exists. Re-run the command to promote it."
        )
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
