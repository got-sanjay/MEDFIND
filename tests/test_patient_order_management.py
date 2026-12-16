import unittest
from datetime import datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.security import create_access_token
from app.database import Base, get_db
from app.main import app as api
from app.models.medicine import Medicine, Pharmacy, PharmacyInventory
from app.models.order import Order, OrderItem
from app.models.user import User
from app.services.medicine_catalog import create_medicine


class PatientOrderManagementTests(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        self.session = sessionmaker(bind=engine, expire_on_commit=False)

        def override_db():
            with self.session() as db:
                yield db

        api.dependency_overrides[get_db] = override_db
        self.client = TestClient(api)
        self._seed_order()

    def tearDown(self) -> None:
        api.dependency_overrides.clear()

    def _seed_order(self, order_status: str = "PLACED") -> None:
        with self.session() as db:
            db.add_all([
                User(
                    user_id=1,
                    name="Patient One",
                    email="patient1@example.com",
                    phone_number="9000000001",
                    password_hash="x",
                    role="PATIENT",
                    is_verified=1,
                    is_active=1,
                ),
                User(
                    user_id=2,
                    name="Pharmacy Owner",
                    email="pharmacy@example.com",
                    phone_number="9000000002",
                    password_hash="x",
                    role="PHARMACY",
                    is_verified=1,
                    is_active=1,
                ),
                User(
                    user_id=3,
                    name="Patient Two",
                    email="patient2@example.com",
                    phone_number="9000000003",
                    password_hash="x",
                    role="PATIENT",
                    is_verified=1,
                    is_active=1,
                ),
            ])
            db.add(Pharmacy(
                pharmacy_id=50,
                user_id=2,
                pharmacy_name="Test Pharmacy",
                license_number="TEST-50",
                latitude=Decimal("11.0"),
                longitude=Decimal("77.0"),
                address="1 Test Road",
                is_active=1,
            ))
            db.add_all([
                create_medicine(
                    db,
                    medicine_id=10,
                    brand_name="Medicine A",
                    generic_name="Generic A",
                    category="Test",
                    is_scheduled_drug=0,
                    formulation_strength="10 mg",
                ),
                create_medicine(
                    db,
                    medicine_id=11,
                    brand_name="Medicine B",
                    generic_name="Generic B",
                    category="Test",
                    is_scheduled_drug=0,
                    formulation_strength="20 mg",
                ),
                create_medicine(
                    db,
                    medicine_id=12,
                    brand_name="Medicine C",
                    generic_name="Generic C",
                    category="Test",
                    is_scheduled_drug=0,
                    formulation_strength="30 mg",
                ),
            ])
            db.flush()
            db.add_all([
                PharmacyInventory(
                    inventory_id=100,
                    pharmacy_id=50,
                    medicine_id=10,
                    stock_quantity=8,
                    batch_number="BATCH-A",
                    unit_price=Decimal("5.00"),
                    reorder_threshold=1,
                ),
                PharmacyInventory(
                    inventory_id=101,
                    pharmacy_id=50,
                    medicine_id=11,
                    stock_quantity=9,
                    batch_number="BATCH-B",
                    unit_price=Decimal("10.00"),
                    reorder_threshold=1,
                ),
                PharmacyInventory(
                    inventory_id=102,
                    pharmacy_id=50,
                    medicine_id=12,
                    stock_quantity=5,
                    batch_number="BATCH-C",
                    unit_price=Decimal("3.50"),
                    reorder_threshold=1,
                ),
            ])
            db.add(Order(
                order_id=20,
                patient_id=1,
                pharmacy_id=50,
                total_amount=Decimal("20.00"),
                order_status=order_status,
                fulfillment_type="PICKUP",
                created_at=datetime.now(),
                items=[
                    OrderItem(
                        order_item_id=200,
                        medicine_id=10,
                        quantity=2,
                        price_at_booking=Decimal("5.00"),
                    ),
                    OrderItem(
                        order_item_id=201,
                        medicine_id=11,
                        quantity=1,
                        price_at_booking=Decimal("10.00"),
                    ),
                ],
            ))
            db.commit()

    def _headers(self, user_id: int = 1, role: str = "PATIENT") -> dict[str, str]:
        token = create_access_token(user_id=user_id, role=role)
        return {"Authorization": f"Bearer {token}"}

    def _stock(self, medicine_id: int) -> int:
        with self.session() as db:
            inventory = db.execute(
                select(PharmacyInventory).where(
                    PharmacyInventory.pharmacy_id == 50,
                    PharmacyInventory.medicine_id == medicine_id,
                )
            ).scalar_one()
            return inventory.stock_quantity

    def _set_order_status(self, order_status: str) -> None:
        with self.session() as db:
            order = db.get(Order, 20)
            assert order is not None
            order.order_status = order_status
            db.commit()

    def test_patient_edits_quantity_and_delivery_before_fulfillment(self) -> None:
        response = self.client.put(
            "/api/v1/orders/20",
            headers=self._headers(),
            json={
                "fulfillment_type": "DELIVERY",
                "delivery_address": "12 Main Road, Coimbatore, Tamil Nadu, 641001",
                "prescription_id": None,
                "items": [{"medicine_id": 10, "quantity": 4}],
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["order_status"], "PLACED")
        self.assertEqual(body["fulfillment_type"], "DELIVERY")
        self.assertEqual(body["delivery_address"], "12 Main Road, Coimbatore, Tamil Nadu, 641001")
        self.assertEqual(Decimal(body["total_amount"]), Decimal("20.00"))
        self.assertEqual([(item["medicine_id"], item["quantity"]) for item in body["items"]], [(10, 4)])
        self.assertEqual(self._stock(10), 6)
        self.assertEqual(self._stock(11), 10)

    def test_patient_can_add_another_medicine_from_the_same_pharmacy(self) -> None:
        available = self.client.get(
            "/api/v1/orders/20/available-medicines?query=Medicine%20C",
            headers=self._headers(),
        )
        self.assertEqual(available.status_code, 200, available.text)
        self.assertEqual([item["medicine_id"] for item in available.json()], [12])

        response = self.client.put(
            "/api/v1/orders/20",
            headers=self._headers(),
            json={
                "fulfillment_type": "PICKUP",
                "delivery_address": None,
                "prescription_id": None,
                "items": [
                    {"medicine_id": 10, "quantity": 2},
                    {"medicine_id": 11, "quantity": 1},
                    {"medicine_id": 12, "quantity": 3},
                ],
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(Decimal(body["total_amount"]), Decimal("30.50"))
        self.assertEqual(
            [(item["medicine_id"], item["quantity"]) for item in body["items"]],
            [(10, 2), (11, 1), (12, 3)],
        )
        self.assertEqual(self._stock(12), 2)

    def test_patient_cancels_order_and_stock_is_restored(self) -> None:
        response = self.client.delete("/api/v1/orders/20", headers=self._headers())

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["order_status"], "CANCELLED")
        self.assertEqual(self._stock(10), 10)
        self.assertEqual(self._stock(11), 10)

        history = self.client.get("/api/v1/orders", headers=self._headers())
        self.assertEqual(history.status_code, 200, history.text)
        self.assertEqual(history.json()["results"][0]["order_status"], "CANCELLED")

    def test_only_order_owner_can_edit_or_cancel(self) -> None:
        payload = {
            "fulfillment_type": "PICKUP",
            "delivery_address": None,
            "prescription_id": None,
            "items": [{"medicine_id": 10, "quantity": 2}],
        }

        edit_response = self.client.put(
            "/api/v1/orders/20",
            headers=self._headers(user_id=3),
            json=payload,
        )
        cancel_response = self.client.delete(
            "/api/v1/orders/20",
            headers=self._headers(user_id=3),
        )

        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(cancel_response.status_code, 404)
        self.assertEqual(self._stock(10), 8)

    def test_cancellation_is_rejected_after_pharmacy_fulfillment_starts(self) -> None:
        self._set_order_status("READY_FOR_PICKUP")
        patient_response = self.client.delete("/api/v1/orders/20", headers=self._headers())
        pharmacy_response = self.client.patch(
            "/api/v1/pharmacies/orders/20/status",
            headers=self._headers(user_id=2, role="PHARMACY"),
            json={"status": "CANCELLED"},
        )

        self.assertEqual(patient_response.status_code, 409)
        self.assertEqual(pharmacy_response.status_code, 409)
        self.assertEqual(self._stock(10), 8)

    def test_pharmacy_cancellation_of_placed_order_restores_stock(self) -> None:
        response = self.client.patch(
            "/api/v1/pharmacies/orders/20/status",
            headers=self._headers(user_id=2, role="PHARMACY"),
            json={"status": "CANCELLED"},
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["order_status"], "CANCELLED")
        self.assertEqual(self._stock(10), 10)
        self.assertEqual(self._stock(11), 10)


if __name__ == "__main__":
    unittest.main()
