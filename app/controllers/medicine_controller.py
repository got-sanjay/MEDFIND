from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.medicine import Medicine, PharmacyInventory
from app.models.medicine import Pharmacy
from app.schemas.medicine_schema import (
    MedicineSearchPaginationResponse,
    MedicineSearchResponse,
    PharmacyInventoryResponse,
)
from app.services.geo_service import filter_and_sort_by_proximity

router = APIRouter(prefix="/medicines", tags=["Medicines"])


@router.get(
    "",
    response_model=MedicineSearchPaginationResponse,
    status_code=status.HTTP_200_OK,
    summary="Search medicines and locate nearby pharmacies with available stock",
)
def get_medicines_nearby(
    query: str | None = Query(
        default=None,
        description="Search medicine by brand name, generic name, or category",
    ),
    latitude: float = Query(
        ...,
        ge=-90.0,
        le=90.0,
        description="Patient's current latitude coordinate",
    ),
    longitude: float = Query(
        ...,
        ge=-180.0,
        le=180.0,
        description="Patient's current longitude coordinate",
    ),
    radius_km: float = Query(
        default=10.0,
        gt=0,
        le=500.0,
        description="Search radius in kilometers (default: 10 km)",
    ),
    page: int = Query(default=1, ge=1, description="Page number"),
    limit: int = Query(default=20, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
) -> MedicineSearchPaginationResponse:
    # 1. Base query for Medicines with optional search filter
    base_filter = []
    if query:
        search_pattern = f"%{query.strip()}%"
        base_filter.append(
            or_(
                Medicine.brand_name.ilike(search_pattern),
                Medicine.generic_name.ilike(search_pattern),
                Medicine.category.ilike(search_pattern),
            )
        )

    # Count total matching medicines
    count_stmt = select(func.count(Medicine.medicine_id))
    if base_filter:
        count_stmt = count_stmt.where(*base_filter)
    total_medicines = db.execute(count_stmt).scalar_one()

    # Fetch medicines with eagerly loaded inventory & active pharmacies
    offset = (page - 1) * limit
    stmt = (
        select(Medicine)
        .options(
            selectinload(Medicine.inventory_items)
            .selectinload(PharmacyInventory.pharmacy)
        )
        .order_by(Medicine.brand_name.asc())
        .offset(offset)
        .limit(limit)
    )
    if base_filter:
        stmt = stmt.where(*base_filter)

    medicines = db.execute(stmt).scalars().all()

    # 2. Process each medicine and locate nearby stocked pharmacies
    results: list[MedicineSearchResponse] = []

    for med in medicines:
        raw_inventory_list: list[dict] = []
        for inv in med.inventory_items:
            pharmacy: Pharmacy = inv.pharmacy
            if pharmacy and pharmacy.is_active == 1 and inv.stock_quantity > 0:
                raw_inventory_list.append(
                    {
                        "pharmacy_id": pharmacy.pharmacy_id,
                        "pharmacy_name": pharmacy.pharmacy_name,
                        "license_number": pharmacy.license_number,
                        "address": pharmacy.address,
                        "latitude": float(pharmacy.latitude),
                        "longitude": float(pharmacy.longitude),
                        "inventory_id": inv.inventory_id,
                        "stock_quantity": inv.stock_quantity,
                        "batch_number": inv.batch_number,
                        "unit_price": inv.unit_price,
                    }
                )

        nearby_pharmacies = filter_and_sort_by_proximity(
            records=raw_inventory_list,
            user_lat=latitude,
            user_lon=longitude,
            max_radius_km=radius_km,
        )

        results.append(
            MedicineSearchResponse(
                medicine_id=med.medicine_id,
                brand_name=med.brand_name,
                generic_name=med.generic_name,
                category=med.category,
                is_scheduled_drug=bool(med.is_scheduled_drug),
                available_pharmacies=[
                    PharmacyInventoryResponse(**p) for p in nearby_pharmacies
                ],
            )
        )

    return MedicineSearchPaginationResponse(
        total_medicines=total_medicines,
        page=page,
        limit=limit,
        results=results,
    )
