import itertools
from dataclasses import dataclass
from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.extensions import DrugInteraction
from app.models.medicine import Medicine


@dataclass
class InteractionResult:
    medicine_a_id: int
    medicine_a_name: str
    medicine_b_id: int
    medicine_b_name: str
    severity_level: str
    clinical_warning: str


def check_drug_interactions(
    medicine_ids: list[int],
    db: Session,
    allow_doctor_override: bool = False,
) -> list[InteractionResult]:
    """
    Cross-checks all pairwise combinations of medicine IDs against the DRUG_INTERACTIONS table.
    If any interaction has severity_level == 'SEVERE' and allow_doctor_override is False,
    raises HTTP 400 Bad Request with safety details.
    """
    unique_ids = list(set(medicine_ids))
    if len(unique_ids) < 2:
        return []

    # Fetch medicine names for clinical reporting
    meds_stmt = select(Medicine).where(Medicine.medicine_id.in_(unique_ids))
    medicines = db.execute(meds_stmt).scalars().all()
    med_names = {m.medicine_id: m.brand_name for m in medicines}

    # Generate pairwise combinations
    pairs = list(itertools.combinations(unique_ids, 2))

    # Query all reciprocal combinations in DRUG_INTERACTIONS
    conditions = [
        or_(
            (DrugInteraction.medicine_id_a == id1) & (DrugInteraction.medicine_id_b == id2),
            (DrugInteraction.medicine_id_a == id2) & (DrugInteraction.medicine_id_b == id1),
        )
        for id1, id2 in pairs
    ]

    stmt = select(DrugInteraction).where(or_(*conditions))
    interactions = db.execute(stmt).scalars().all()

    detected: list[InteractionResult] = []
    severe_warnings: list[str] = []

    for inter in interactions:
        name_a = med_names.get(inter.medicine_id_a, f"Medicine #{inter.medicine_id_a}")
        name_b = med_names.get(inter.medicine_id_b, f"Medicine #{inter.medicine_id_b}")

        item = InteractionResult(
            medicine_a_id=inter.medicine_id_a,
            medicine_a_name=name_a,
            medicine_b_id=inter.medicine_id_b,
            medicine_b_name=name_b,
            severity_level=inter.severity_level,
            clinical_warning=inter.clinical_warning,
        )
        detected.append(item)

        if inter.severity_level.upper() == "SEVERE":
            severe_warnings.append(
                f"CRITICAL DDI: {name_a} + {name_b} -> {inter.clinical_warning}"
            )

    # Block automated order placement on severe DDI unless overridden
    if severe_warnings and not allow_doctor_override:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "SEVERE_DRUG_INTERACTION_DETECTED",
                "message": "Order blocked due to severe drug-drug interactions. Clinical override required.",
                "severe_interactions": severe_warnings,
            },
        )

    return detected
