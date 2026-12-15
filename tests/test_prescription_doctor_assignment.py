import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.security import create_access_token
from app.database import Base, get_db
from app.main import app as api
from app.models.order import Prescription, VerificationLog
from app.models.user import Doctor, Hospital, User


class PrescriptionDoctorAssignmentTests(unittest.TestCase):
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
                    self._user(1, "Patient One", "PATIENT"),
                    self._user(2, "Patient Two", "PATIENT"),
                    self._user(3, "Dr. Active", "DOCTOR"),
                    self._user(4, "Dr. Unverified", "DOCTOR", verified=0),
                    self._user(5, "Dr. Inactive", "DOCTOR", active=0),
                ]
            )
            db.add(
                Hospital(
                    hospital_id=1,
                    hospital_name="City Hospital",
                    reg_number="HOSP-1",
                    address="1 Main Road",
                    contact_email="hospital@example.com",
                    city="Coimbatore",
                    state="Tamil Nadu",
                )
            )
            db.flush()
            db.add_all(
                [
                    Doctor(
                        doctor_id=10,
                        user_id=3,
                        hospital_id=1,
                        license_number="DOC-10",
                        specialization="Cardiology",
                    ),
                    Doctor(
                        doctor_id=11,
                        user_id=4,
                        hospital_id=1,
                        license_number="DOC-11",
                        specialization="General Medicine",
                    ),
                    Doctor(
                        doctor_id=12,
                        user_id=5,
                        hospital_id=1,
                        license_number="DOC-12",
                        specialization="Cardiology",
                    ),
                ]
            )
            db.flush()
            db.add_all(
                [
                    self._prescription(101, 1),
                    self._prescription(102, 1, assigned_doctor_id=10),
                    self._prescription(103, 1, assigned_doctor_id=11),
                    self._prescription(104, 1, status="PASSED"),
                    self._prescription(105, 2),
                ]
            )
            db.add(
                VerificationLog(
                    verification_id=1,
                    prescription_id=104,
                    doctor_id=10,
                    hospital_id=1,
                    status="APPROVED",
                    remarks="Reviewed by active doctor.",
                )
            )
            db.commit()

    @staticmethod
    def _user(
        user_id: int,
        name: str,
        role: str,
        verified: int = 1,
        active: int = 1,
    ) -> User:
        return User(
            user_id=user_id,
            name=name,
            email=f"user{user_id}@example.com",
            phone_number=f"+15550000{user_id:03d}",
            password_hash="test-hash",
            role=role,
            is_verified=verified,
            is_active=active,
        )

    @staticmethod
    def _prescription(
        prescription_id: int,
        patient_id: int,
        status: str = "PENDING",
        assigned_doctor_id: int | None = None,
    ) -> Prescription:
        return Prescription(
            prescription_id=prescription_id,
            patient_id=patient_id,
            assigned_doctor_id=assigned_doctor_id,
            image_url=f"/static/prescriptions/rx_{prescription_id}.png",
            cv_extracted_text="Prescription text",
            cv_verification_status=status,
        )

    @staticmethod
    def _headers(user_id: int, role: str) -> dict[str, str]:
        token = create_access_token(user_id=user_id, role=role)
        return {"Authorization": f"Bearer {token}"}

    def test_available_doctors_only_lists_verified_active_matches(self) -> None:
        response = self.client.get(
            "/api/v1/prescriptions/available-doctors?search=cardio",
            headers=self._headers(1, "PATIENT"),
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            response.json(),
            [
                {
                    "doctor_id": 10,
                    "name": "Dr. Active",
                    "specialization": "Cardiology",
                    "hospital_name": "City Hospital",
                    "hospital_city": "Coimbatore",
                    "hospital_state": "Tamil Nadu",
                }
            ],
        )

    def test_patient_can_assign_only_their_pending_prescription(self) -> None:
        assigned = self.client.patch(
            "/api/v1/prescriptions/101/doctor",
            headers=self._headers(1, "PATIENT"),
            json={"doctor_id": 10},
        )

        self.assertEqual(assigned.status_code, 200, assigned.text)
        self.assertEqual(assigned.json()["assigned_doctor_id"], 10)
        self.assertEqual(assigned.json()["assigned_doctor_name"], "Dr. Active")

        completed_prescription = self.client.patch(
            "/api/v1/prescriptions/104/doctor",
            headers=self._headers(1, "PATIENT"),
            json={"doctor_id": 10},
        )
        self.assertEqual(completed_prescription.status_code, 409)

        another_patient_prescription = self.client.patch(
            "/api/v1/prescriptions/105/doctor",
            headers=self._headers(1, "PATIENT"),
            json={"doctor_id": 10},
        )
        self.assertEqual(another_patient_prescription.status_code, 404)

        unavailable_doctor = self.client.patch(
            "/api/v1/prescriptions/101/doctor",
            headers=self._headers(1, "PATIENT"),
            json={"doctor_id": 11},
        )
        self.assertEqual(unavailable_doctor.status_code, 404)

    def test_doctors_only_review_assigned_prescriptions_and_own_history(self) -> None:
        review_queue = self.client.get(
            "/api/v1/prescriptions",
            headers=self._headers(3, "DOCTOR"),
        )
        self.assertEqual(review_queue.status_code, 200, review_queue.text)
        self.assertEqual(
            {item["prescription_id"] for item in review_queue.json()["results"]},
            {101, 102, 104, 105},
        )

        own_history = self.client.get(
            "/api/v1/prescriptions?reviewed_by_me=true",
            headers=self._headers(3, "DOCTOR"),
        )
        self.assertEqual(own_history.status_code, 200, own_history.text)
        self.assertEqual(
            [item["prescription_id"] for item in own_history.json()["results"]],
            [104],
        )

        forbidden_review = self.client.patch(
            "/api/v1/prescriptions/103/verifications",
            headers=self._headers(3, "DOCTOR"),
            json={"status": "APPROVED", "remarks": "Reviewed prescription."},
        )
        self.assertEqual(forbidden_review.status_code, 403)
