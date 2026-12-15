import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database import Base, get_db
from app.main import app as api
from app.models.medicine import Pharmacy
from app.models.user import Hospital, User


class RegistrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine, expire_on_commit=False)

        def override_db():
            with self.session() as db:
                yield db

        api.dependency_overrides[get_db] = override_db
        self.client = TestClient(api)

    def tearDown(self) -> None:
        api.dependency_overrides.clear()
        self.engine.dispose()

    def _request_code(self, email: str, phone_number: str) -> tuple[str, str]:
        with patch("app.controllers.auth_controller.send_registration_otp") as sender:
            response = self.client.post(
                "/api/v1/auth/register/otp",
                json={
                    "channel": "email",
                    "email": email,
                    "phone_number": phone_number,
                },
            )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["challenge_id"], sender.call_args.args[2]

    def test_registration_code_can_be_requested_by_sms(self) -> None:
        with patch("app.controllers.auth_controller.send_registration_otp") as sender:
            response = self.client.post(
                "/api/v1/auth/register/otp",
                json={
                    "channel": "sms",
                    "email": "sms@example.com",
                    "phone_number": "+15551234567",
                },
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(sender.call_args.args[:2], ("sms", "+15551234567"))
        self.assertGreater(response.json()["resend_after_seconds"], 0)

    def _register(self, name: str, email: str, phone_number: str, challenge_id: str, code: str):
        return self.client.post(
            "/api/v1/auth/register",
            json={
                "name": name,
                "email": email,
                "phone_number": phone_number,
                "password": "SecurePassw0rd!",
                "confirm_password": "SecurePassw0rd!",
                "role": "PATIENT",
                "otp_challenge_id": challenge_id,
                "otp_code": code,
            },
        )

    def test_multiple_accounts_can_share_a_phone_number_after_email_otp(self) -> None:
        shared_phone = "+15551234567"
        first_challenge, first_code = self._request_code("one@example.com", shared_phone)
        first_response = self._register(
            "First User", "one@example.com", shared_phone, first_challenge, first_code
        )
        self.assertEqual(first_response.status_code, 201, first_response.text)

        second_challenge, second_code = self._request_code("two@example.com", shared_phone)
        second_response = self._register(
            "Second User", "two@example.com", shared_phone, second_challenge, second_code
        )
        self.assertEqual(second_response.status_code, 201, second_response.text)

        with self.session() as db:
            users = db.scalars(select(User).where(User.phone_number == shared_phone)).all()
            self.assertEqual(len(users), 2)

    def test_wrong_otp_does_not_create_an_account_and_can_be_retried(self) -> None:
        phone_number = "+15551234568"
        challenge_id, code = self._request_code("retry@example.com", phone_number)

        incorrect_code = "000000" if code != "000000" else "000001"
        incorrect = self._register(
            "Retry User", "retry@example.com", phone_number, challenge_id, incorrect_code
        )
        self.assertEqual(incorrect.status_code, 400)
        self.assertIn("Incorrect verification code", incorrect.json()["detail"])

        valid = self._register(
            "Retry User", "retry@example.com", phone_number, challenge_id, code
        )
        self.assertEqual(valid.status_code, 201, valid.text)

    def test_doctor_and_pharmacy_roles_register_with_their_profiles(self) -> None:
        doctor_email = "doctor@example.com"
        doctor_phone = "+15551234569"
        doctor_challenge, doctor_code = self._request_code(doctor_email, doctor_phone)
        doctor_response = self.client.post(
            "/api/v1/auth/register",
            json={
                "name": "Dr. Example",
                "email": doctor_email,
                "phone_number": doctor_phone,
                "password": "SecurePassw0rd!",
                "confirm_password": "SecurePassw0rd!",
                "role": "DOCTOR",
                "otp_challenge_id": doctor_challenge,
                "otp_code": doctor_code,
                "license_number": "TN-MED-123",
                "specialization": "Cardiology",
                "hospital_name": "Example Hospital",
                "hospital_registration_number": "TN-HOSP-123",
                "hospital_address": "123 Main Road",
                "hospital_city": "Coimbatore",
                "hospital_state": "Tamil Nadu",
                "hospital_contact_email": "admin@example.com",
            },
        )
        self.assertEqual(doctor_response.status_code, 201, doctor_response.text)
        self.assertEqual(doctor_response.json()["role"], "DOCTOR")

        pharmacy_email = "pharmacy@example.com"
        pharmacy_phone = "+15551234570"
        pharmacy_challenge, pharmacy_code = self._request_code(pharmacy_email, pharmacy_phone)
        pharmacy_response = self.client.post(
            "/api/v1/auth/register",
            json={
                "name": "Pharmacy Owner",
                "email": pharmacy_email,
                "phone_number": pharmacy_phone,
                "password": "SecurePassw0rd!",
                "confirm_password": "SecurePassw0rd!",
                "role": "PHARMACY",
                "otp_challenge_id": pharmacy_challenge,
                "otp_code": pharmacy_code,
                "license_number": "TN-PHARM-123",
                "pharmacy_name": "Example Pharmacy",
                "pharmacy_address": "45 Market Street",
                "pharmacy_city": "Coimbatore",
                "pharmacy_state": "Tamil Nadu",
                "latitude": 11.0168,
                "longitude": 76.9558,
            },
        )
        self.assertEqual(pharmacy_response.status_code, 201, pharmacy_response.text)
        self.assertEqual(pharmacy_response.json()["role"], "PHARMACY")
        with self.session() as db:
            hospital = db.scalar(select(Hospital).where(Hospital.reg_number == "TN-HOSP-123"))
            pharmacy = db.scalar(select(Pharmacy).where(Pharmacy.license_number == "TN-PHARM-123"))
            self.assertEqual((hospital.city, hospital.state), ("Coimbatore", "Tamil Nadu"))
            self.assertEqual((pharmacy.city, pharmacy.state), ("Coimbatore", "Tamil Nadu"))

    def test_registration_does_not_assign_a_legacy_hospital_location(self) -> None:
        with self.session() as db:
            db.add(Hospital(
                hospital_name="Legacy Hospital",
                reg_number="LEGACY-HOSP-1",
                address="123 Old Road",
                contact_email="legacy@example.com",
            ))
            db.commit()

        email = "legacy-doctor@example.com"
        phone_number = "+15551234571"
        challenge_id, code = self._request_code(email, phone_number)
        response = self.client.post(
            "/api/v1/auth/register",
            json={
                "name": "Legacy Doctor",
                "email": email,
                "phone_number": phone_number,
                "password": "SecurePassw0rd!",
                "confirm_password": "SecurePassw0rd!",
                "role": "DOCTOR",
                "otp_challenge_id": challenge_id,
                "otp_code": code,
                "license_number": "LEGACY-DOC-1",
                "specialization": "General",
                "hospital_name": "Legacy Hospital",
                "hospital_registration_number": "LEGACY-HOSP-1",
                "hospital_address": "123 Old Road",
                "hospital_city": "Coimbatore",
                "hospital_state": "Tamil Nadu",
                "hospital_contact_email": "legacy@example.com",
            },
        )

        self.assertEqual(response.status_code, 409, response.text)
        with self.session() as db:
            hospital = db.scalar(select(Hospital).where(Hospital.reg_number == "LEGACY-HOSP-1"))
            self.assertIsNone(hospital.city)
            self.assertIsNone(hospital.state)
            self.assertIsNone(db.scalar(select(User).where(User.email == email)))


if __name__ == "__main__":
    unittest.main()
