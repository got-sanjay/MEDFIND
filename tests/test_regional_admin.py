import unittest
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.security import create_access_token, verify_password
from app.database import Base, get_db
from app.main import app as api
from app.models.medicine import Pharmacy
from app.models.regional_admin import RegionalAdminScope
from app.models.user import Doctor, Hospital, User


class RegionalAdminAccessTests(unittest.TestCase):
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
        self._seed_records()

    def tearDown(self) -> None:
        api.dependency_overrides.clear()
        self.engine.dispose()

    def _seed_records(self) -> None:
        with self.session() as db:
            db.add_all(
                [
                    self._user(1, "ADMIN"),
                    self._user(2, "ADMIN"),
                    self._user(3, "PHARMACY", verified=0),
                    self._user(4, "PHARMACY"),
                    self._user(5, "PHARMACY"),
                    self._user(6, "DOCTOR", verified=0),
                    self._user(7, "DOCTOR"),
                    self._user(8, "DOCTOR"),
                ]
            )
            db.flush()
            db.add(
                RegionalAdminScope(
                    user_id=2,
                    city="Coimbatore",
                    state="Tamil Nadu",
                    created_by_user_id=1,
                )
            )
            db.add_all(
                [
                    Pharmacy(
                        pharmacy_id=1,
                        user_id=3,
                        pharmacy_name="Regional Pharmacy",
                        license_number="PHARM-1",
                        latitude=Decimal("11.0"),
                        longitude=Decimal("76.0"),
                        address="1 Main Road",
                        city="Coimbatore",
                        state="Tamil Nadu",
                    ),
                    Pharmacy(
                        pharmacy_id=2,
                        user_id=4,
                        pharmacy_name="Other City Pharmacy",
                        license_number="PHARM-2",
                        latitude=Decimal("13.0"),
                        longitude=Decimal("80.0"),
                        address="2 Main Road",
                        city="Chennai",
                        state="Tamil Nadu",
                    ),
                    Pharmacy(
                        pharmacy_id=3,
                        user_id=5,
                        pharmacy_name="Unassigned Pharmacy",
                        license_number="PHARM-3",
                        latitude=Decimal("12.0"),
                        longitude=Decimal("77.0"),
                        address="3 Main Road",
                    ),
                    Hospital(
                        hospital_id=1,
                        hospital_name="Regional Hospital",
                        reg_number="HOSP-1",
                        address="1 Hospital Road",
                        contact_email="one@hospital.example",
                        city="Coimbatore",
                        state="Tamil Nadu",
                    ),
                    Hospital(
                        hospital_id=2,
                        hospital_name="Other City Hospital",
                        reg_number="HOSP-2",
                        address="2 Hospital Road",
                        contact_email="two@hospital.example",
                        city="Chennai",
                        state="Tamil Nadu",
                    ),
                    Hospital(
                        hospital_id=3,
                        hospital_name="Unassigned Hospital",
                        reg_number="HOSP-3",
                        address="3 Hospital Road",
                        contact_email="three@hospital.example",
                    ),
                ]
            )
            db.flush()
            db.add_all(
                [
                    Doctor(
                        doctor_id=1,
                        user_id=6,
                        hospital_id=1,
                        license_number="DOC-1",
                        specialization="General",
                    ),
                    Doctor(
                        doctor_id=2,
                        user_id=7,
                        hospital_id=2,
                        license_number="DOC-2",
                        specialization="General",
                    ),
                    Doctor(
                        doctor_id=3,
                        user_id=8,
                        hospital_id=3,
                        license_number="DOC-3",
                        specialization="General",
                    ),
                ]
            )
            db.commit()

    @staticmethod
    def _user(user_id: int, role: str, verified: int = 1) -> User:
        return User(
            user_id=user_id,
            name=f"User {user_id}",
            email=f"user{user_id}@example.com",
            phone_number=f"+15550000{user_id:03d}",
            password_hash="test-hash",
            role=role,
            is_verified=verified,
            is_active=1,
        )

    @staticmethod
    def _headers(user_id: int) -> dict[str, str]:
        token = create_access_token(user_id=user_id, role="ADMIN")
        return {"Authorization": f"Bearer {token}"}

    def test_regional_overview_and_lists_only_include_assigned_businesses(self) -> None:
        headers = self._headers(2)

        overview = self.client.get("/api/v1/admin/overview", headers=headers)
        self.assertEqual(overview.status_code, 200, overview.text)
        body = overview.json()
        self.assertEqual(body["admin"]["is_global_admin"], False)
        self.assertEqual(body["admin"]["region_city"], "Coimbatore")
        self.assertEqual(body["totals"], {
            "users": None,
            "pharmacies": 1,
            "doctors": 1,
            "prescriptions": None,
            "orders": None,
        })
        self.assertEqual(body["pending"], {
            "doctor_accounts": 1,
            "pharmacy_accounts": 1,
            "prescriptions": None,
        })
        self.assertEqual(body["recent_activity"], [])
        self.assertEqual(body["pending_prescriptions"], [])

        pharmacies = self.client.get("/api/v1/admin/pharmacies", headers=headers)
        self.assertEqual(pharmacies.status_code, 200, pharmacies.text)
        pharmacy_rows = pharmacies.json()["results"]
        self.assertEqual([row["pharmacy_id"] for row in pharmacy_rows], [1])
        self.assertIsNone(pharmacy_rows[0]["inventory_count"])
        self.assertIsNone(pharmacy_rows[0]["order_count"])
        filtered_pharmacies = self.client.get(
            "/api/v1/admin/pharmacies?search=Regional&verification=pending",
            headers=headers,
        )
        self.assertEqual(filtered_pharmacies.status_code, 200, filtered_pharmacies.text)
        self.assertEqual([row["pharmacy_id"] for row in filtered_pharmacies.json()["results"]], [1])

        doctors = self.client.get("/api/v1/admin/doctors", headers=headers)
        self.assertEqual(doctors.status_code, 200, doctors.text)
        self.assertEqual([row["doctor_id"] for row in doctors.json()["results"]], [1])
        filtered_doctors = self.client.get(
            "/api/v1/admin/doctors?search=Regional&verification=pending",
            headers=headers,
        )
        self.assertEqual(filtered_doctors.status_code, 200, filtered_doctors.text)
        self.assertEqual([row["doctor_id"] for row in filtered_doctors.json()["results"]], [1])

    def test_regional_admin_cannot_retrieve_other_or_unassigned_businesses(self) -> None:
        headers = self._headers(2)
        for path in (
            "/api/v1/admin/pharmacies/2",
            "/api/v1/admin/pharmacies/3",
            "/api/v1/admin/doctors/2",
            "/api/v1/admin/doctors/3",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path, headers=headers).status_code, 404)

        response = self.client.patch(
            "/api/v1/admin/pharmacies/2/status",
            headers=headers,
            json={"is_active": False},
        )
        self.assertEqual(response.status_code, 404)

    def test_pharmacy_rejection_deactivates_account_and_approval_activates_it(self) -> None:
        headers = self._headers(2)
        rejected = self.client.patch(
            "/api/v1/admin/pharmacies/1/verification",
            headers=headers,
            json={"approved": False, "remarks": "License details could not be verified."},
        )

        self.assertEqual(rejected.status_code, 200, rejected.text)
        self.assertEqual(rejected.json()["verification_status"], "PENDING")
        self.assertEqual(rejected.json()["is_active"], 0)
        with self.session() as db:
            pharmacy = db.get(Pharmacy, 1)
            self.assertEqual(pharmacy.is_active, 0)
            self.assertEqual(pharmacy.user.is_active, 0)
            self.assertEqual(pharmacy.user.is_verified, 0)

        approved = self.client.patch(
            "/api/v1/admin/pharmacies/1/verification",
            headers=headers,
            json={"approved": True},
        )

        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertEqual(approved.json()["verification_status"], "VERIFIED")
        self.assertEqual(approved.json()["is_active"], 1)
        with self.session() as db:
            pharmacy = db.get(Pharmacy, 1)
            self.assertEqual(pharmacy.is_active, 1)
            self.assertEqual(pharmacy.user.is_active, 1)
            self.assertEqual(pharmacy.user.is_verified, 1)

    def test_regional_admin_cannot_move_business_out_of_assigned_region(self) -> None:
        headers = self._headers(2)
        pharmacy_response = self.client.patch(
            "/api/v1/admin/pharmacies/1",
            headers=headers,
            json={
                "pharmacy_name": "Regional Pharmacy",
                "license_number": "PHARM-1",
                "address": "1 Main Road",
                "city": "Chennai",
                "state": "Tamil Nadu",
                "latitude": 11.0,
                "longitude": 76.0,
            },
        )
        self.assertEqual(pharmacy_response.status_code, 403, pharmacy_response.text)

        doctor_response = self.client.patch(
            "/api/v1/admin/doctors/1",
            headers=headers,
            json={
                "name": "User 6",
                "specialization": "General",
                "license_number": "DOC-1",
                "hospital_name": "Regional Hospital",
                "hospital_address": "1 Hospital Road",
                "hospital_city": "Chennai",
                "hospital_state": "Tamil Nadu",
            },
        )
        self.assertEqual(doctor_response.status_code, 403, doctor_response.text)

        with self.session() as db:
            pharmacy = db.get(Pharmacy, 1)
            hospital = db.get(Hospital, 1)
            self.assertEqual((pharmacy.city, pharmacy.state), ("Coimbatore", "Tamil Nadu"))
            self.assertEqual((hospital.city, hospital.state), ("Coimbatore", "Tamil Nadu"))

    def test_regional_admin_is_blocked_from_global_and_sensitive_routes(self) -> None:
        headers = self._headers(2)
        for path in (
            "/api/v1/admin/users",
            "/api/v1/admin/users/3/orders",
            "/api/v1/admin/users/3/prescriptions",
            "/api/v1/admin/pharmacies/1/inventory",
            "/api/v1/admin/pharmacies/1/orders",
            "/api/v1/admin/doctors/1/prescriptions",
            "/api/v1/admin/prescriptions",
            "/api/v1/admin/orders",
            "/api/v1/admin/analytics",
            "/api/v1/prescriptions",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path, headers=headers).status_code, 403)

        create_response = self.client.post(
            "/api/v1/admin/regional-admins",
            headers=headers,
            json={
                "name": "Another Regional Admin",
                "email": "another-regional@example.com",
                "phone_number": "+15550000999",
                "city": "Madurai",
                "state": "Tamil Nadu",
                "password": "AnotherAdminPass1!",
                "confirm_password": "AnotherAdminPass1!",
            },
        )
        self.assertEqual(create_response.status_code, 403)

    def test_global_admin_can_assign_locations_and_create_regional_admin(self) -> None:
        headers = self._headers(1)
        pharmacy_response = self.client.patch(
            "/api/v1/admin/pharmacies/3",
            headers=headers,
            json={
                "pharmacy_name": "Unassigned Pharmacy",
                "license_number": "PHARM-3",
                "address": "3 Main Road",
                "city": "Madurai",
                "state": "Tamil Nadu",
                "latitude": 12.0,
                "longitude": 77.0,
            },
        )
        self.assertEqual(pharmacy_response.status_code, 200, pharmacy_response.text)
        self.assertEqual(pharmacy_response.json()["city"], "Madurai")

        doctor_response = self.client.patch(
            "/api/v1/admin/doctors/3",
            headers=headers,
            json={
                "name": "User 8",
                "specialization": "General",
                "license_number": "DOC-3",
                "hospital_name": "Unassigned Hospital",
                "hospital_address": "3 Hospital Road",
                "hospital_city": "Madurai",
                "hospital_state": "Tamil Nadu",
            },
        )
        self.assertEqual(doctor_response.status_code, 200, doctor_response.text)
        self.assertEqual(doctor_response.json()["hospital_city"], "Madurai")

        create_response = self.client.post(
            "/api/v1/admin/regional-admins",
            headers=headers,
            json={
                "name": "Madurai Regional Admin",
                "email": "madurai-admin@example.com",
                "phone_number": "+15550000888",
                "city": "Madurai",
                "state": "Tamil Nadu",
                "password": "MaduraiAdminPass1!",
                "confirm_password": "MaduraiAdminPass1!",
            },
        )
        self.assertEqual(create_response.status_code, 201, create_response.text)
        credentials = create_response.json()
        self.assertNotIn("password", credentials)
        self.assertNotIn("password_hash", credentials)
        with self.session() as db:
            user = db.get(User, credentials["user_id"])
            scope = db.get(RegionalAdminScope, credentials["user_id"])
            self.assertEqual(user.role, "ADMIN")
            self.assertTrue(verify_password("MaduraiAdminPass1!", user.password_hash))
            self.assertEqual((scope.city, scope.state), ("Madurai", "Tamil Nadu"))

        self.assertEqual(self.client.get(
            "/api/v1/admin/overview",
            headers=self._headers(credentials["user_id"]),
        ).json()["admin"]["is_global_admin"], False)

    def test_regional_admin_creation_rejects_mismatched_passwords(self) -> None:
        password = "SensitiveTestPass1!"
        response = self.client.post(
            "/api/v1/admin/regional-admins",
            headers=self._headers(1),
            json={
                "name": "Mismatch Regional Admin",
                "email": "mismatch-admin@example.com",
                "phone_number": "+15550000777",
                "city": "Madurai",
                "state": "Tamil Nadu",
                "password": password,
                "confirm_password": "DifferentTestPass1!",
            },
        )

        self.assertEqual(response.status_code, 422, response.text)
        self.assertNotIn(password, response.text)
        with self.session() as db:
            self.assertIsNone(db.scalar(select(User).where(User.email == "mismatch-admin@example.com")))


if __name__ == "__main__":
    unittest.main()
