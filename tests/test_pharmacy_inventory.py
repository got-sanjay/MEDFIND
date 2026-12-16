from pathlib import Path
from io import BytesIO
import unittest
from decimal import Decimal

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.security import create_access_token
from app.database import Base, get_db
from app.main import app as api
from app.models.medicine import Medicine, Pharmacy, PharmacyInventory
from app.models.user import User
from app.services.medicine_catalog import create_medicine


class PharmacyInventoryTests(unittest.TestCase):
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
        self._seed_catalog_and_pharmacy()

    def tearDown(self) -> None:
        api.dependency_overrides.clear()
        self.engine.dispose()

    def _seed_catalog_and_pharmacy(self) -> None:
        with self.session() as db:
            db.add(
                User(
                    user_id=1,
                    name="Pharmacy Owner",
                    email="pharmacy@example.com",
                    phone_number="9000000001",
                    password_hash="x",
                    role="PHARMACY",
                    is_verified=1,
                    is_active=1,
                )
            )
            db.add(
                Pharmacy(
                    pharmacy_id=10,
                    user_id=1,
                    pharmacy_name="New Pharmacy",
                    license_number="PHARMACY-10",
                    latitude=Decimal("11.0"),
                    longitude=Decimal("77.0"),
                    address="1 Test Road",
                    is_active=1,
                )
            )
            db.add_all(
                [
                    create_medicine(
                        db,
                        medicine_id=20,
                        brand_name="Medicine A",
                        generic_name="Generic A",
                        category="Test",
                        is_scheduled_drug=0,
                        formulation_strength="10 mg",
                    ),
                    create_medicine(
                        db,
                        medicine_id=21,
                        brand_name="Medicine B",
                        generic_name="Generic B",
                        category="Test",
                        is_scheduled_drug=0,
                        formulation_strength="20 mg",
                    ),
                ]
            )
            db.commit()

    def _headers(self) -> dict[str, str]:
        token = create_access_token(user_id=1, role="PHARMACY")
        return {"Authorization": f"Bearer {token}"}

    def test_public_medicine_suggestions_include_full_catalog_names_without_stock(self) -> None:
        response = self.client.get(
            "/api/v1/medicines/suggestions?query=Generic%20B",
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(
            response.json(),
            [
                {
                    "medicine_id": 21,
                    "brand_name": "Medicine B",
                    "generic_name": "Generic B",
                    "formulation_strength": "20 mg",
                }
            ],
        )

    def test_new_pharmacy_can_search_catalog_and_add_first_inventory_batch(self) -> None:
        catalog = self.client.get(
            "/api/v1/pharmacies/inventory/medicines?query=Generic%20B",
            headers=self._headers(),
        )
        self.assertEqual(catalog.status_code, 200, catalog.text)
        self.assertEqual([item["medicine_id"] for item in catalog.json()], [21])

        empty_inventory = self.client.get(
            "/api/v1/pharmacies/inventory",
            headers=self._headers(),
        )
        self.assertEqual(empty_inventory.status_code, 200, empty_inventory.text)
        self.assertEqual(empty_inventory.json(), [])

        added = self.client.put(
            "/api/v1/pharmacies/inventory",
            headers=self._headers(),
            json={
                "inventory": [
                    {
                        "medicine_id": 21,
                        "batch_number": "FIRST-BATCH",
                        "stock_quantity": 25,
                        "unit_price": "12.50",
                        "expiry_date": "2027-12-31",
                        "reorder_threshold": 4,
                    }
                ]
            },
        )
        self.assertEqual(added.status_code, 200, added.text)
        self.assertEqual(added.json()["updated_items"][0]["brand_name"], "Medicine B")
        self.assertEqual(added.json()["updated_items"][0]["stock_quantity"], 25)
        self.assertEqual(added.json()["updated_items"][0]["reorder_threshold"], 4)

        with self.session() as db:
            records = db.scalars(select(PharmacyInventory)).all()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].pharmacy_id, 10)

    def test_csv_import_matches_catalog_and_only_updates_nonblank_fields(self) -> None:
        with self.session() as db:
            db.add(
                PharmacyInventory(
                    pharmacy_id=10,
                    medicine_id=21,
                    batch_number="BATCH-21",
                    stock_quantity=5,
                    unit_price=Decimal("12.50"),
                    expiry_date=None,
                )
            )
            db.commit()

        response = self.client.post(
            "/api/v1/pharmacies/inventory/import",
            headers=self._headers(),
            files={
                "file": (
                    "stock.csv",
                    "medicine_name,batch_number,stock_quantity,unit_price\n"
                    "Medicine B,BATCH-21,0,\n",
                    "text/csv",
                )
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["created_count"], 0)
        self.assertEqual(response.json()["updated_count"], 1)
        with self.session() as db:
            saved = db.scalars(select(PharmacyInventory)).one()
            self.assertEqual(saved.stock_quantity, 0)
            self.assertEqual(saved.unit_price, Decimal("12.50"))

    def test_xlsx_import_adds_batch_and_unmatched_rows_abort_the_import(self) -> None:
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(
            ["medicine_name", "strength", "batch_number", "stock_quantity", "unit_price", "expiry_date"]
        )
        sheet.append(["Generic A", "10 mg", "EXCEL-BATCH", 8, 7.25, "2027-12-31"])
        file_content = BytesIO()
        workbook.save(file_content)

        imported = self.client.post(
            "/api/v1/pharmacies/inventory/import",
            headers=self._headers(),
            files={"file": ("stock.xlsx", file_content.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )

        self.assertEqual(imported.status_code, 200, imported.text)
        self.assertEqual(imported.json()["created_count"], 1)
        with self.session() as db:
            saved = db.scalars(select(PharmacyInventory)).one()
            self.assertEqual(saved.medicine_id, 20)
            self.assertEqual(saved.batch_number, "EXCEL-BATCH")

        invalid = self.client.post(
            "/api/v1/pharmacies/inventory/import",
            headers=self._headers(),
            files={
                "file": (
                    "invalid.csv",
                    "medicine_name,batch_number,stock_quantity,unit_price\n"
                    "Medicine A,VALID-BATCH,4,2.50\n"
                    "Not In Catalog,UNKNOWN-BATCH,3,1.00\n",
                    "text/csv",
                )
            },
        )
        self.assertEqual(invalid.status_code, 422)
        with self.session() as db:
            records = db.scalars(select(PharmacyInventory)).all()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].batch_number, "EXCEL-BATCH")

    def test_import_matches_seeded_demo_brand_names_without_demo_prefix(self) -> None:
        with self.session() as db:
            db.add_all(
                [
                    create_medicine(
                        db,
                        medicine_id=22,
                        brand_name="DEMO Dolo 650",
                        generic_name="Paracetamol",
                        category="Analgesic",
                        is_scheduled_drug=0,
                        formulation_strength="650 mg",
                    ),
                    create_medicine(
                        db,
                        medicine_id=23,
                        brand_name="DEMO Azithral 500",
                        generic_name="Azithromycin",
                        category="Antibiotic",
                        is_scheduled_drug=1,
                        formulation_strength="500 mg",
                    ),
                ]
            )
            db.commit()

        upload = {
            "file": (
                "stock.csv",
                "brand_name,strength,batch_number,stock_qty,unit_mrp_inr\n"
                "Dolo 650,650mg,DOLO-BATCH,8,30.90\n"
                "Azithral 500,500 mg,AZI-BATCH,6,131.80\n",
                "text/csv",
            ),
        }
        response = self.client.post(
            "/api/v1/pharmacies/inventory/import",
            headers=self._headers(),
            files=upload,
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["created_count"], 2)
        self.assertFalse(response.json()["requires_confirmation"])
        with self.session() as db:
            inventory = db.scalars(
                select(PharmacyInventory).order_by(PharmacyInventory.inventory_id)
            ).all()
            self.assertEqual(
                [(item.medicine_id, item.batch_number) for item in inventory],
                [(22, "DOLO-BATCH"), (23, "AZI-BATCH")],
            )

    def test_dataset_headers_preview_new_medicine_and_require_owner_confirmation(self) -> None:
        dataset_row = (
            "brand_name,generic_name,dosage_form,strength,therapeutic_class,rx_required,"
            "batch_number,expiry_date,stock_qty,reorder_threshold,unit_mrp_inr,purchase_price_inr\n"
            "Sample Brand,Sample Generic,Tablet,25 mg,Test Category,False,"
            "SAMPLE-BATCH,2028-06-30,12,3,23.50,17.00\n"
        )
        upload = {
            "file": ("medicine_inventory_dataset.csv", dataset_row, "text/csv"),
        }
        preview = self.client.post(
            "/api/v1/pharmacies/inventory/import",
            headers=self._headers(),
            files=upload,
        )

        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertTrue(preview.json()["requires_confirmation"])
        self.assertEqual(preview.json()["new_medicines"][0]["brand_name"], "Sample Brand")
        with self.session() as db:
            self.assertEqual(len(db.scalars(select(Medicine)).all()), 2)
            self.assertEqual(db.scalars(select(PharmacyInventory)).all(), [])

        imported = self.client.post(
            "/api/v1/pharmacies/inventory/import",
            headers=self._headers(),
            data={"confirm_new_medicines": "true"},
            files=upload,
        )
        self.assertEqual(imported.status_code, 200, imported.text)
        self.assertFalse(imported.json()["requires_confirmation"])
        self.assertEqual(imported.json()["created_count"], 1)
        with self.session() as db:
            medicine = db.scalars(select(Medicine).where(Medicine.brand_name == "Sample Brand")).one()
            inventory = db.scalars(select(PharmacyInventory)).one()
            self.assertEqual(medicine.generic_name, "Sample Generic")
            self.assertEqual(medicine.category, "Test Category")
            self.assertEqual(medicine.is_scheduled_drug, 0)
            self.assertEqual(inventory.stock_quantity, 12)
            self.assertEqual(inventory.unit_price, Decimal("23.50"))
            self.assertEqual(inventory.reorder_threshold, 3)

    def test_provided_medicine_inventory_dataset_imports_after_approval(self) -> None:
        dataset_path = Path(__file__).resolve().parents[1] / "assests" / "medicine_inventory_dataset.csv"
        upload = {
            "file": (
                dataset_path.name,
                dataset_path.read_bytes(),
                "text/csv",
            ),
        }
        preview = self.client.post(
            "/api/v1/pharmacies/inventory/import",
            headers=self._headers(),
            files=upload,
        )

        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertTrue(preview.json()["requires_confirmation"])
        self.assertGreater(len(preview.json()["new_medicines"]), 0)
        with self.session() as db:
            self.assertEqual(len(db.scalars(select(PharmacyInventory)).all()), 0)

        imported = self.client.post(
            "/api/v1/pharmacies/inventory/import",
            headers=self._headers(),
            data={"confirm_new_medicines": "true"},
            files=upload,
        )

        self.assertEqual(imported.status_code, 200, imported.text)
        self.assertEqual(imported.json()["imported_count"], 52)
        with self.session() as db:
            self.assertEqual(len(db.scalars(select(Medicine)).all()), 54)
            self.assertEqual(len(db.scalars(select(PharmacyInventory)).all()), 52)


if __name__ == "__main__":
    unittest.main()
