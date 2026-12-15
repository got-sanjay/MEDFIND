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
            confirm_password="SecurePassw0rd!",
            otp_challenge_id="00000000-0000-0000-0000-000000000000",
            otp_code="123456",
        )

        self.assertEqual(request.role, "PATIENT")

    def test_public_registration_accepts_doctor_and_pharmacy_profiles(self) -> None:
        doctor = UserRegisterRequest(
            name="Dr. Example",
            email="doctor@example.com",
            phone_number="+15551234567",
            password="SecurePassw0rd!",
            confirm_password="SecurePassw0rd!",
            role="DOCTOR",
            otp_challenge_id="00000000-0000-0000-0000-000000000000",
            otp_code="123456",
            license_number="TN-MED-123",
            specialization="Cardiology",
            hospital_name="Example Hospital",
            hospital_registration_number="TN-HOSP-123",
            hospital_address="123 Main Road",
            hospital_city="Coimbatore",
            hospital_state="Tamil Nadu",
            hospital_contact_email="admin@example.com",
        )
        pharmacy = UserRegisterRequest(
            name="Pharmacy Owner",
            email="pharmacy@example.com",
            phone_number="+15551234568",
            password="SecurePassw0rd!",
            confirm_password="SecurePassw0rd!",
            role="PHARMACY",
            otp_challenge_id="00000000-0000-0000-0000-000000000000",
            otp_code="123456",
            license_number="TN-PHARM-123",
            pharmacy_name="Example Pharmacy",
            pharmacy_address="45 Market Street",
            pharmacy_city="Coimbatore",
            pharmacy_state="Tamil Nadu",
            latitude=11.0168,
            longitude=76.9558,
        )

        self.assertEqual(doctor.role, "DOCTOR")
        self.assertEqual(pharmacy.role, "PHARMACY")

    def test_public_registration_rejects_admin_role(self) -> None:
        for role in ("ADMIN",):
            with self.subTest(role=role), self.assertRaises(ValidationError):
                UserRegisterRequest(
                    name="Example User",
                    email="user@example.com",
                    phone_number="+15551234567",
                    password="SecurePassw0rd!",
                    confirm_password="SecurePassw0rd!",
                    otp_challenge_id="00000000-0000-0000-0000-000000000000",
                    otp_code="123456",
                    role=role,
                )

    def test_registration_rejects_mismatched_password_confirmation(self) -> None:
        with self.assertRaises(ValidationError):
            UserRegisterRequest(
                name="Example User",
                email="user@example.com",
                phone_number="+15551234567",
                password="SecurePassw0rd!",
                confirm_password="DifferentPassw0rd!",
                otp_challenge_id="00000000-0000-0000-0000-000000000000",
                otp_code="123456",
            )


if __name__ == "__main__":
    unittest.main()
