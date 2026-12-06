import argparse
from getpass import getpass
from typing import Callable

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.security import get_password_hash, verify_password
from app.database import SessionLocal, engine
from app.models.user import User

email_adapter = TypeAdapter(EmailStr)


def _prompt_email() -> str:
    try:
        return str(email_adapter.validate_python(input("Account email: ").strip())).lower()
    except ValidationError as exc:
        raise ValueError("Enter a valid email address.") from exc


def _prompt_new_password() -> str:
    password = getpass("New password (12-64 characters): ")
    if not 12 <= len(password) <= 64:
        raise ValueError("The password must be between 12 and 64 characters.")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("The password cannot exceed 72 UTF-8 bytes.")
    if password != getpass("Confirm new password: "):
        raise ValueError("The passwords did not match.")
    return password


def create_admin() -> int:
    name = input("Admin full name: ").strip()
    if not 2 <= len(name) <= 100:
        raise ValueError("The name must be between 2 and 100 characters.")

    email = _prompt_email()
    phone_number = input("Admin phone number: ").strip()
    if not 7 <= len(phone_number) <= 20:
        raise ValueError("The phone number must be between 7 and 20 characters.")
    password = _prompt_new_password()

    with SessionLocal() as db:
        existing_email = db.scalar(select(User.user_id).where(User.email == email))
        existing_phone = db.scalar(
            select(User.user_id).where(User.phone_number == phone_number)
        )
        if existing_email is not None:
            raise ValueError("An account already uses that email address.")
        if existing_phone is not None:
            raise ValueError("An account already uses that phone number.")

        admin = User(
            name=name,
            email=email,
            phone_number=phone_number,
            password_hash=get_password_hash(password),
            role="ADMIN",
            is_verified=1,
        )
        db.add(admin)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ValueError(
                "The admin account could not be created because the email or phone number is already in use."
            ) from exc

        print(f"Admin account created (user ID {admin.user_id}).")
    return 0


def reset_doctor_password() -> int:
    email = _prompt_email()
    password = _prompt_new_password()

    with SessionLocal() as db:
        doctor = db.scalar(select(User).where(User.email == email))
        if doctor is None or doctor.role != "DOCTOR":
            raise ValueError("No doctor account exists for that email address.")

        doctor.password_hash = get_password_hash(password)
        try:
            db.commit()
        except SQLAlchemyError as exc:
            db.rollback()
            raise ValueError(
                "The password could not be updated; no password change was saved."
            ) from exc

        print("Doctor password updated. Sign in with the new password.")
    return 0


def check_login() -> int:
    email = _prompt_email()
    password = getpass("Password to check (hidden): ")

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            print("No account with that email exists in this configured database.")
            return 1
        if user.role not in {"DOCTOR", "ADMIN"}:
            print("This account is not a doctor or admin account.")
            return 1
        if not verify_password(password, user.password_hash):
            print(
                f"The password does not match the {user.role} account in this configured database."
            )
            return 1

        print(
            f"The password matches the {user.role} account in this configured database."
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check credentials, provision an admin, or reset a doctor's password."
    )
    commands: dict[str, Callable[[], int]] = {
        "create-admin": create_admin,
        "reset-doctor-password": reset_doctor_password,
        "check-login": check_login,
    }
    parser.add_argument("command", choices=commands)
    args = parser.parse_args()

    try:
        return commands[args.command]()
    except ValueError as exc:
        parser.exit(status=1, message=f"Error: {exc}\n")
    except SQLAlchemyError:
        parser.exit(
            status=1,
            message="Database operation failed; no password or account data was changed.\n",
        )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        engine.dispose()
