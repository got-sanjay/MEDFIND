from getpass import getpass
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from app.core.security import get_password_hash
from app.database import engine


def main() -> None:
    name = input("Enter your name: ")
    email = input("Enter your email: ")
    phone = input("Enter your phone number: ")
    password = getpass("New password (8–64 characters): ")
    if not 8 <= len(password) <= 64:
        raise SystemExit("Password must be 8–64 characters.")

    role = input("Enter your role (patient/admin/doctor/pharmacy): ").upper()
    if role not in {"PATIENT", "ADMIN", "DOCTOR", "PHARMACY"}:
        raise SystemExit("Role must be patient, admin, doctor, or pharmacy.")

    try:
        with engine.begin() as connection:
            duplicate_fields = []
            if connection.execute(
                text("select 1 from users where email = :email"),
                {"email": email},
            ).first():
                duplicate_fields.append("email")
            if connection.execute(
                text("select 1 from users where phone_number = :phone"),
                {"phone": phone},
            ).first():
                duplicate_fields.append("phone number")
            if duplicate_fields:
                raise SystemExit(
                    f"An account with this {' and '.join(duplicate_fields)} already exists."
                )

            connection.execute(
                text(
                    "insert into users "
                    "(name, email, phone_number, password_hash, role, is_verified) "
                    "values (:name, :email, :phone, :hash, :role, :is_verified)"
                ),
                {
                    "name": name,
                    "email": email,
                    "phone": phone,
                    "hash": get_password_hash(password),
                    "role": role,
                    "is_verified": 1,
                },
            )
    except IntegrityError as exc:
        raise SystemExit(
            "The account could not be created because a unique value already exists. "
            "Check the email and phone number, then try again."
        ) from exc

    print(f"Account created for {email}.")


if __name__ == "__main__":
    main()
