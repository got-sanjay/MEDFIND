"""Add clearly labeled, synthetic Perundurai pharmacy and inventory records to SQLite."""

import secrets
from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.core.security import get_password_hash
from app.database import Base, SessionLocal, engine
from app.models import Medicine, Pharmacy, PharmacyInventory, User
from app.services.medicine_catalog import create_medicine

DEMO_PHARMACIES = (
    {
        "name": "DEMO Perundurai Community Pharmacy",
        "email": "perundurai-demo-pharmacy@example.com",
        "phone": "DEMO-PER-0001",
        "license": "DEMO-PER-0001",
        "latitude": Decimal("11.2750"),
        "longitude": Decimal("77.5830"),
        "address": "DEMO DATA ONLY - approximate Perundurai town center, Erode District, Tamil Nadu",
    },
    {
        "name": "DEMO Perundurai East Pharmacy",
        "email": "perundurai-east-demo-pharmacy@example.com",
        "phone": "DEMO-PER-0002",
        "license": "DEMO-PER-0002",
        "latitude": Decimal("11.2820"),
        "longitude": Decimal("77.6020"),
        "address": "DEMO DATA ONLY - approximate Perundurai east area, Erode District, Tamil Nadu",
    },
    {
        "name": "DEMO Perundurai West Pharmacy",
        "email": "perundurai-west-demo-pharmacy@example.com",
        "phone": "DEMO-PER-0003",
        "license": "DEMO-PER-0003",
        "latitude": Decimal("11.2680"),
        "longitude": Decimal("77.5630"),
        "address": "DEMO DATA ONLY - approximate Perundurai west area, Erode District, Tamil Nadu",
    },
)

DEMO_MEDICINES = (
    {
        "brand_name": "DEMO Paracetamol 500 mg",
        "generic_name": "Paracetamol",
        "category": "Analgesic - demo listing",
        "formulation_strength": "500 mg",
        "is_scheduled_drug": 0,
        "batch_number": "DEMO-PER-PARA-01",
        "stock_quantity": 40,
        "unit_price": Decimal("10.00"),
    },
    {
        "brand_name": "DEMO Cetirizine 10 mg",
        "generic_name": "Cetirizine",
        "category": "Antihistamine - demo listing",
        "formulation_strength": "10 mg",
        "is_scheduled_drug": 0,
        "batch_number": "DEMO-PER-CET-01",
        "stock_quantity": 25,
        "unit_price": Decimal("5.00"),
    },
    {
        "brand_name": "DEMO Oral Rehydration Salts",
        "generic_name": "Oral Rehydration Salts",
        "category": "Oral rehydration - demo listing",
        "formulation_strength": "Single-use sachet",
        "is_scheduled_drug": 0,
        "batch_number": "DEMO-PER-ORS-01",
        "stock_quantity": 30,
        "unit_price": Decimal("15.00"),
    },
    {
        "brand_name": "DEMO Omeprazole 20 mg",
        "generic_name": "Omeprazole",
        "category": "Acid reducer - demo listing",
        "formulation_strength": "20 mg",
        "is_scheduled_drug": 0,
        "batch_number": "DEMO-PER-OME-01",
        "stock_quantity": 20,
        "unit_price": Decimal("8.00"),
    },
    {
        "brand_name": "DEMO Dolo 650",
        "generic_name": "Paracetamol",
        "category": "Analgesic - demo listing",
        "formulation_strength": "650 mg",
        "is_scheduled_drug": 0,
        "batch_number": "DEMO-PER-DOLO-01",
        "stock_quantity": 35,
        "unit_price": Decimal("18.00"),
    },
    {
        "brand_name": "DEMO Augmentin 625",
        "generic_name": "Amoxicillin + Clavulanic Acid",
        "category": "Antibiotic - demo listing",
        "formulation_strength": "625 mg",
        "is_scheduled_drug": 1,
        "batch_number": "DEMO-PER-AUG-01",
        "stock_quantity": 18,
        "unit_price": Decimal("99.00"),
    },
    {
        "brand_name": "DEMO Azithral 500",
        "generic_name": "Azithromycin",
        "category": "Antibiotic - demo listing",
        "formulation_strength": "500 mg",
        "is_scheduled_drug": 1,
        "batch_number": "DEMO-PER-AZI-01",
        "stock_quantity": 16,
        "unit_price": Decimal("25.00"),
    },
    {
        "brand_name": "DEMO Pantocid 40",
        "generic_name": "Pantoprazole",
        "category": "Demo listing",
        "formulation_strength": "40 mg",
        "is_scheduled_drug": 1,
        "batch_number": "DEMO-PER-PAN-01",
        "stock_quantity": 20,
        "unit_price": Decimal("30.00"),
    },
    {
        "brand_name": "DEMO Montair LC",
        "generic_name": "Montelukast + Levocetirizine",
        "category": "Demo listing",
        "formulation_strength": "10 mg / 5 mg",
        "is_scheduled_drug": 1,
        "batch_number": "DEMO-PER-MON-01",
        "stock_quantity": 14,
        "unit_price": Decimal("35.00"),
    },
)


def seed_demo_data() -> None:
    if not engine.url.drivername.startswith("sqlite"):
        raise SystemExit("Refusing to seed non-SQLite database; set DATABASE_URL to the local SQLite file.")

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for pharmacy_index, pharmacy_data in enumerate(DEMO_PHARMACIES):
            user = db.scalar(select(User).where(User.email == pharmacy_data["email"]))
            if user is not None and user.role != "PHARMACY":
                raise SystemExit(
                    f"{pharmacy_data['email']} belongs to a non-pharmacy account; no records changed."
                )
            if user is None:
                user = User(
                    name=f"DEMO Pharmacy Operator {pharmacy_index + 1}",
                    email=pharmacy_data["email"],
                    phone_number=pharmacy_data["phone"],
                    password_hash=get_password_hash(secrets.token_urlsafe(32)),
                    role="PHARMACY",
                    is_verified=0,
                    is_active=1,
                    city="Perundurai",
                    state="Tamil Nadu",
                )
                db.add(user)
                db.flush()

            pharmacy = db.scalar(select(Pharmacy).where(Pharmacy.user_id == user.user_id))
            if pharmacy is None:
                license_owner = db.scalar(
                    select(Pharmacy.pharmacy_id).where(
                        Pharmacy.license_number == pharmacy_data["license"]
                    )
                )
                if license_owner is not None:
                    raise SystemExit(
                        f"Demo licence {pharmacy_data['license']} is already in use; no records changed."
                    )
                pharmacy = Pharmacy(
                    user_id=user.user_id,
                    pharmacy_name=pharmacy_data["name"],
                    license_number=pharmacy_data["license"],
                    latitude=pharmacy_data["latitude"],
                    longitude=pharmacy_data["longitude"],
                    address=pharmacy_data["address"],
                    is_active=1,
                )
                db.add(pharmacy)
                db.flush()

            for item in DEMO_MEDICINES:
                medicine = db.scalar(
                    select(Medicine).where(Medicine.brand_name == item["brand_name"])
                )
                if medicine is None:
                    medicine = create_medicine(
                        db,
                        brand_name=item["brand_name"],
                        generic_name=item["generic_name"],
                        category=item["category"],
                        is_scheduled_drug=item["is_scheduled_drug"],
                        formulation_strength=item["formulation_strength"],
                    )
                    db.flush()

                batch_number = item["batch_number"]
                if pharmacy_index:
                    batch_number = f"{batch_number}-LOC{pharmacy_index + 1:02d}"
                inventory = db.scalar(
                    select(PharmacyInventory).where(
                        PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id,
                        PharmacyInventory.medicine_id == medicine.medicine_id,
                        PharmacyInventory.batch_number == batch_number,
                    )
                )
                if inventory is None:
                    db.add(
                        PharmacyInventory(
                            pharmacy_id=pharmacy.pharmacy_id,
                            medicine_id=medicine.medicine_id,
                            stock_quantity=item["stock_quantity"],
                            batch_number=batch_number,
                            unit_price=item["unit_price"],
                            expiry_date=date(2028, 12, 31),
                            reorder_threshold=5,
                        )
                    )

        db.commit()

    print("Added/verified three clearly labeled Perundurai demo pharmacies and their demo stock records.")
    print("This synthetic data is not a real pharmacy, verified inventory, or medical advice.")


if __name__ == "__main__":
    seed_demo_data()
