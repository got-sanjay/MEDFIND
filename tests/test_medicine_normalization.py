import unittest

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.database import Base
from app.models.medicine import Ingredient, Medicine, MedicineCategory
from app.services.medicine_catalog import (
    create_medicine,
    generic_name_matches,
    matching_component_medicine_ids,
)


class MedicineNormalizationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)

    def tearDown(self) -> None:
        self.session.close()
        self.engine.dispose()

    def test_components_and_categories_are_shared_relations(self) -> None:
        db = self.session
        medicine = create_medicine(
            db,
            brand_name="Combination A",
            generic_name="Ingredient A + Ingredient B",
            category="Analgesic / NSAID",
            is_scheduled_drug=0,
            formulation_strength="10 mg / 5 mg",
            salt_composition="Salt A + Salt B",
        )
        reordered = create_medicine(
            db,
            brand_name="Combination B",
            generic_name="ingredient b + ingredient a",
            category="NSAID / analgesic",
            is_scheduled_drug=0,
            formulation_strength="5 mg / 10 mg",
        )
        extra_component = create_medicine(
            db,
            brand_name="Combination C",
            generic_name="Ingredient A + Ingredient B + Ingredient C",
            category="Analgesic",
            is_scheduled_drug=0,
            formulation_strength="10 mg / 5 mg / 1 mg",
        )
        db.flush()

        self.assertEqual(medicine.generic_name, "Ingredient A + Ingredient B")
        self.assertEqual(medicine.category, "Analgesic / NSAID")
        self.assertEqual(medicine.salt_composition, "Salt A + Salt B")
        self.assertEqual(medicine.formulation_strength, "10 mg / 5 mg")
        self.assertIsNone(medicine.formulation_label)
        active_components = [
            link for link in medicine.ingredient_links if link.component_role == "ACTIVE"
        ]
        self.assertEqual([link.component_strength for link in active_components], ["10 mg", "5 mg"])
        self.assertEqual(
            db.scalar(select(func.count()).select_from(Ingredient)),
            5,
        )
        self.assertEqual(
            db.scalar(select(func.count()).select_from(MedicineCategory)),
            2,
        )

        matching_ids = matching_component_medicine_ids(db, medicine, "ACTIVE")
        self.assertEqual(matching_ids, {medicine.medicine_id, reordered.medicine_id})
        self.assertNotIn(extra_component.medicine_id, matching_ids)

        full_name_matches = db.scalars(
            select(Medicine).where(
                generic_name_matches("%Ingredient A + Ingredient B%")
            )
        ).all()
        self.assertEqual(
            {item.medicine_id for item in full_name_matches},
            {medicine.medicine_id, reordered.medicine_id, extra_component.medicine_id},
        )


if __name__ == "__main__":
    unittest.main()
