from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.medicine import Medicine, Pharmacy, PharmacyInventory
from app.schemas.advanced_schema import GenericSubstituteItem, SubstituteSearchResponse
from app.services.geo_service import calculate_haversine_distance
from app.services.medicine_catalog import (
    matching_component_medicine_ids,
    medicine_catalog_load_options,
)

router = APIRouter(prefix="/medicines", tags=["Medicines"])


@router.get(
    "/{medicine_id}/substitutes",
    response_model=SubstituteSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Recommend generic chemical substitutes when brand medicine is out of stock nearby",
)
def get_generic_substitutes(
    medicine_id: int,
    latitude: float = Query(..., ge=-90.0, le=90.0, description="User latitude"),
    longitude: float = Query(..., ge=-180.0, le=180.0, description="User longitude"),
    radius_km: float = Query(default=10.0, gt=0, le=500.0, description="Proximity search radius"),
    db: Session = Depends(get_db),
) -> SubstituteSearchResponse:
    # 1. Fetch requested medicine
    target_med = db.execute(
        select(Medicine).where(Medicine.medicine_id == medicine_id)
    ).scalar_one_or_none()

    if not target_med:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine with ID {medicine_id} not found in catalog",
        )

    # 2. Check if requested brand is in stock within radius
    target_stock_stmt = (
        select(PharmacyInventory, Pharmacy)
        .join(Pharmacy, PharmacyInventory.pharmacy_id == Pharmacy.pharmacy_id)
        .where(
            PharmacyInventory.medicine_id == target_med.medicine_id,
            Pharmacy.is_active == 1,
            PharmacyInventory.stock_quantity > 0,
        )
    )
    target_stocks = db.execute(target_stock_stmt).all()

    is_in_stock_nearby = False
    ref_price = Decimal("0.00")

    for inv, pharm in target_stocks:
        dist = calculate_haversine_distance(
            lat1=latitude,
            lon1=longitude,
            lat2=float(pharm.latitude),
            lon2=float(pharm.longitude),
        )
        if dist <= radius_km:
            is_in_stock_nearby = True
            ref_price = Decimal(str(inv.unit_price))
            break

    # If no local stock found for price baseline, take catalogue average or 0
    if ref_price == Decimal("0.00") and target_stocks:
        ref_price = Decimal(str(target_stocks[0][0].unit_price))

    # 3. Find products with the same normalized active-ingredient set.
    matching_ids = matching_component_medicine_ids(db, target_med, "ACTIVE")
    if target_med.salt_composition:
        matching_ids &= matching_component_medicine_ids(db, target_med, "SALT")

    substitute_meds_stmt = (
        select(Medicine)
        .options(*medicine_catalog_load_options())
        .where(
            Medicine.medicine_id != target_med.medicine_id,
            Medicine.medicine_id.in_(matching_ids),
        )
    )
    substitute_meds = db.execute(substitute_meds_stmt).scalars().all()
    sub_med_ids = [m.medicine_id for m in substitute_meds]
    sub_map = {m.medicine_id: m for m in substitute_meds}

    substitute_results: list[GenericSubstituteItem] = []

    if sub_med_ids:
        # 4. Filter available inventory within radius_km
        inv_stmt = (
            select(PharmacyInventory, Pharmacy)
            .join(Pharmacy, PharmacyInventory.pharmacy_id == Pharmacy.pharmacy_id)
            .where(
                PharmacyInventory.medicine_id.in_(sub_med_ids),
                Pharmacy.is_active == 1,
                PharmacyInventory.stock_quantity > 0,
            )
        )
        inventory_rows = db.execute(inv_stmt).all()

        for inv, pharm in inventory_rows:
            dist = calculate_haversine_distance(
                lat1=latitude,
                lon1=longitude,
                lat2=float(pharm.latitude),
                lon2=float(pharm.longitude),
            )
            if dist <= radius_km:
                matched_sub = sub_map[inv.medicine_id]
                unit_price = Decimal(str(inv.unit_price))
                price_diff = unit_price - ref_price

                substitute_results.append(
                    GenericSubstituteItem(
                        substitute_medicine_id=matched_sub.medicine_id,
                        brand_name=matched_sub.brand_name,
                        generic_name=matched_sub.generic_name,
                        formulation_strength=matched_sub.formulation_strength,
                        salt_composition=matched_sub.salt_composition,
                        pharmacy_id=pharm.pharmacy_id,
                        pharmacy_name=pharm.pharmacy_name,
                        address=pharm.address,
                        distance_km=dist,
                        stock_quantity=inv.stock_quantity,
                        unit_price=unit_price,
                        price_difference=price_diff,
                    )
                )

        # 5. Rank alternatives by price (ascending), then proximity (distance ascending)
        substitute_results.sort(key=lambda s: (s.unit_price, s.distance_km))

    return SubstituteSearchResponse(
        requested_medicine_id=target_med.medicine_id,
        requested_brand_name=target_med.brand_name,
        is_in_stock_nearby=is_in_stock_nearby,
        total_substitutes_found=len(substitute_results),
        substitutes=substitute_results,
    )
