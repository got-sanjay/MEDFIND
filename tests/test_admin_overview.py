import unittest
from datetime import datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registers every table)
from app.core.security import create_access_token
from app.database import Base, get_db
from app.main import app as api
from app.models.medicine import Pharmacy
from app.models.order import Order, Prescription
from app.models.user import Doctor, Hospital, User


class AdminOverviewTests(unittest.TestCase):
    """Runs against in-memory SQLite, so no Oracle server is needed."""

    def setUp(self) -> None:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.session = sessionmaker(bind=engine, expire_on_commit=False)

        def override_db():
            with self.session() as db:
                yield db

        api.dependency_overrides[get_db] = override_db
        self.client = TestClient(api)

    def tearDown(self) -> None:
        api.dependency_overrides.clear()

    def _user(self, user_id: int, role: str, verified: int = 1) -> None:
        with self.session() as db:
            db.add(User(
                user_id=user_id, name=f"User {user_id}", email=f"u{user_id}@example.com",
                phone_number=f"90000000{user_id}", password_hash="x", role=role,
                is_verified=verified, created_at=datetime.now(),
            ))
            db.commit()

    def _get(self, user_id: int, role: str):
        token = create_access_token(user_id=user_id, role=role)
        return self.client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {token}"})

    def test_requires_authentication(self) -> None:
        self.assertEqual(self.client.get("/api/v1/admin/overview").status_code, 401)

    def test_rejects_every_non_admin_role(self) -> None:
        for user_id, role in enumerate(["PATIENT", "DOCTOR", "PHARMACY"], start=1):
            self._user(user_id, role)
            self.assertEqual(self._get(user_id, role).status_code, 403, role)

    def test_reports_counts_charts_and_pending_items(self) -> None:
        self._user(1, "ADMIN")
        self._user(2, "PATIENT", verified=0)
        self._user(3, "DOCTOR", verified=0)
        with self.session() as db:
            db.add(Prescription(
                prescription_id=1, patient_id=2, image_url="/x.png",
                cv_verification_status="PENDING", uploaded_at=datetime.now(),
            ))
            db.add(Order(
                order_id=1, patient_id=2, pharmacy_id=1, total_amount=Decimal("99.50"),
                created_at=datetime.now(),
            ))
            db.commit()

        response = self._get(1, "ADMIN")

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["totals"], {
            "users": 3, "pharmacies": 0, "doctors": 0, "prescriptions": 1, "orders": 1,
        })
        self.assertEqual(body["pending"], {"doctor_accounts": 1, "pharmacy_accounts": 0, "prescriptions": 1})
        self.assertEqual([a["user_id"] for a in body["pending_accounts"]], [3])
        self.assertEqual(len(body["registrations_by_month"]), 6)
        self.assertEqual(body["registrations_by_month"][-1]["count"], 3)
        self.assertEqual(body["orders_by_month"][-1]["count"], 1)
        self.assertEqual(len(body["recent_activity"]), 5)
        self.assertNotIn("password_hash", response.text)

    def test_joined_registration_charts_count_year_month_and_total(self) -> None:
        self._user(1, "ADMIN")
        self._user(2, "PHARMACY")
        self._user(3, "DOCTOR")
        with self.session() as db:
            hospital = Hospital(
                hospital_id=1,
                hospital_name="Test Hospital",
                reg_number="HOSP-1",
                address="Test address",
                contact_email="hospital@example.com",
            )
            db.add(hospital)
            db.flush()
            db.add_all(
                [
                    Pharmacy(
                        pharmacy_id=1,
                        user_id=2,
                        pharmacy_name="Test Pharmacy",
                        license_number="PHARM-1",
                        latitude=Decimal("11.0"),
                        longitude=Decimal("76.0"),
                        address="Test address",
                    ),
                    Doctor(
                        doctor_id=1,
                        user_id=3,
                        hospital_id=hospital.hospital_id,
                        license_number="DOC-1",
                        specialization="General",
                    ),
                ]
            )
            db.commit()

        response = self._get(1, "ADMIN")

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["pharmacy_registrations_by_month"][-1]["count"], 1)
        self.assertEqual(body["doctor_registrations_by_month"][-1]["count"], 1)


if __name__ == "__main__":
    unittest.main()
