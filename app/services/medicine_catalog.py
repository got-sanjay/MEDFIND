import re
import unicodedata

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.models.medicine import (
    Ingredient,
    Medicine,
    MedicineCategory,
    MedicineCategoryLink,
    MedicineIngredient,
)


def create_medicine(
    db: Session,
    *,
    medicine_id: int | None = None,
    brand_name: str,
    generic_name: str,
    category: str,
    is_scheduled_drug: int,
    formulation_strength: str | None,
    salt_composition: str | None = None,
) -> Medicine:
    active_names = _split_values(generic_name, r"\s*\+\s*")
    categories = _split_values(category, r"\s*/\s*")
    salts = _split_values(salt_composition, r"\s*\+\s*")
    strengths = _split_ordered_values(formulation_strength, r"\s*/\s*")
    component_strengths = (
        strengths
        if len(active_names) > 1
        and len(strengths) == len(active_names)
        and all(re.match(r"^\d+(?:\.\d+)?\s*\S+", strength) for strength in strengths)
        else []
    )
    if not active_names:
        raise ValueError("A medicine must have at least one active ingredient.")
    if not categories:
        raise ValueError("A medicine must have at least one category.")

    medicine = Medicine(
        medicine_id=medicine_id,
        brand_name=brand_name.strip(),
        is_scheduled_drug=is_scheduled_drug,
        formulation_label=None if component_strengths else formulation_strength,
    )
    db.add(medicine)

    for role, names in (("ACTIVE", active_names), ("SALT", salts)):
        for position, name in enumerate(names, start=1):
            medicine.ingredient_links.append(
                MedicineIngredient(
                    component_role=role,
                    component_order=position,
                    component_strength=(
                        component_strengths[position - 1]
                        if role == "ACTIVE" and component_strengths
                        else None
                    ),
                    ingredient=_get_or_create_ingredient(db, name),
                )
            )

    for position, name in enumerate(categories, start=1):
        medicine.category_links.append(
            MedicineCategoryLink(
                category_order=position,
                category=_get_or_create_category(db, name),
            )
        )
    return medicine


def generic_name_matches(pattern: str) -> ColumnElement[bool]:
    search_text = pattern.strip("%").strip()
    terms = _split_values(search_text, r"\s*\+\s*")
    if not terms:
        return Medicine.ingredient_links.any(
            MedicineIngredient.component_role == "ACTIVE"
        )
    return and_(
        *(
            Medicine.ingredient_links.any(
                and_(
                    MedicineIngredient.component_role == "ACTIVE",
                    MedicineIngredient.ingredient.has(
                        Ingredient.ingredient_name.ilike(f"%{term}%")
                    ),
                )
            )
            for term in terms
        )
    )


def normalize_medicine_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    normalized = re.sub(r"^demo[\s_-]+", "", normalized)
    return re.sub(r"[^a-z0-9]+", "", normalized)


def medicine_catalog_load_options() -> tuple:
    return (
        selectinload(Medicine.ingredient_links).selectinload(MedicineIngredient.ingredient),
        selectinload(Medicine.category_links).selectinload(MedicineCategoryLink.category),
    )


def matching_component_medicine_ids(
    db: Session,
    medicine: Medicine,
    component_role: str,
) -> set[int]:
    component_ids = {
        link.ingredient_id
        for link in medicine.ingredient_links
        if link.component_role == component_role
    }
    if not component_ids:
        return set()

    matching_subset = (
        select(MedicineIngredient.medicine_id)
        .where(
            MedicineIngredient.component_role == component_role,
            MedicineIngredient.ingredient_id.in_(component_ids),
        )
        .group_by(MedicineIngredient.medicine_id)
        .having(func.count() == len(component_ids))
        .subquery()
    )
    component_count = (
        select(func.count())
        .where(
            MedicineIngredient.medicine_id == Medicine.medicine_id,
            MedicineIngredient.component_role == component_role,
        )
        .scalar_subquery()
    )
    return set(
        db.execute(
            select(Medicine.medicine_id).where(
                Medicine.medicine_id.in_(select(matching_subset.c.medicine_id)),
                component_count == len(component_ids),
            )
        ).scalars()
    )


def _get_or_create_ingredient(db: Session, name: str) -> Ingredient:
    key = _normalized_key(name)
    ingredient = db.scalar(
        select(Ingredient).where(Ingredient.ingredient_key == key)
    )
    if ingredient is None:
        ingredient = Ingredient(ingredient_name=name, ingredient_key=key)
        db.add(ingredient)
        db.flush()
    return ingredient


def _get_or_create_category(db: Session, name: str) -> MedicineCategory:
    key = _normalized_key(name)
    category = db.scalar(
        select(MedicineCategory).where(MedicineCategory.category_key == key)
    )
    if category is None:
        category = MedicineCategory(category_name=name, category_key=key)
        db.add(category)
        db.flush()
    return category


def _split_values(value: str | None, separator: str) -> list[str]:
    if not value:
        return []
    return _unique_values(_split_ordered_values(value, separator))


def _split_ordered_values(value: str | None, separator: str) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in re.split(separator, value) if part.strip()]


def _unique_values(parts: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for part in parts:
        key = _normalized_key(part)
        if part and key not in seen:
            result.append(part)
            seen.add(key)
    return result


def _normalized_key(value: str) -> str:
    return " ".join(value.split()).casefold()
