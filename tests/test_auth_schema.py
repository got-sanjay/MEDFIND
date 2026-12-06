import unittest

from pydantic import ValidationError

from app.schemas.auth_schema import UserRegisterRequest


class UserRegisterRequestTests(unittest.TestCase):
    def test_public_registration_defaults_to_patient(self) -> None:
        request = UserRegisterRequest(
            name="Example User",
            email="user@example.com",
            phone_number="+15551234567",
            password="SecurePassw0rd!",
        )

        self.assertEqual(request.role, "PATIENT")

    def test_public_registration_rejects_privileged_roles(self) -> None:
        for role in ("DOCTOR", "PHARMACY", "ADMIN"):
            with self.subTest(role=role), self.assertRaises(ValidationError):
                UserRegisterRequest(
                    name="Example User",
                    email="user@example.com",
                    phone_number="+15551234567",
                    password="SecurePassw0rd!",
                    role=role,
                )


if __name__ == "__main__":
    unittest.main()
