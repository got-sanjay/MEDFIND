from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.medicine import Medicine, Pharmacy, PharmacyInventory
from app.models.user import User
from app.schemas.medicine_schema import (
    MedicineCatalogSuggestion,
    MedicineSearchPaginationResponse,
    MedicineSearchResultItem,
    PharmacyInventoryResponse,
)
from app.services.geo_service import calculate_haversine_distance
from app.services.medicine_catalog import generic_name_matches, medicine_catalog_load_options

router = APIRouter(prefix="/medicines", tags=["Medicines"])


@router.get(
    "/suggestions",
    response_model=list[MedicineCatalogSuggestion],
    status_code=status.HTTP_200_OK,
    summary="Suggest full medicine names from the shared catalog",
)
def suggest_medicines(
    query: str = Query(
        ...,
        min_length=2,
        max_length=150,
        description="Partial brand or generic medicine name",
    ),
    limit: int = Query(default=5, ge=1, le=10),
    db: Session = Depends(get_db),
) -> list[MedicineCatalogSuggestion]:
    search_term = query.strip()
    if len(search_term) < 2:
        return []

    search_pattern = f"%{search_term}%"
    statement = (
        select(Medicine)
        .options(*medicine_catalog_load_options())
        .where(
            or_(
                Medicine.brand_name.ilike(search_pattern),
                generic_name_matches(search_pattern),
            )
        )
        .order_by(Medicine.brand_name, Medicine.medicine_id)
        .limit(limit)
    )
    return list(db.execute(statement).scalars().all())


@router.get(
    "",
    response_model=MedicineSearchPaginationResponse,
    status_code=status.HTTP_200_OK,
    summary="Search medicines and locate nearby pharmacies with available stock",
)
def get_medicines_nearby(
    query: str | None = Query(
        default=None,
        description="Search medicine by brand name or generic name",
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
    # 1. Join PharmacyInventory, Pharmacy, and Medicine
    stmt = (
        select(
            Medicine,
            PharmacyInventory,
            Pharmacy,
            User,
        )
        .options(*medicine_catalog_load_options())
        .join(PharmacyInventory, Medicine.medicine_id == PharmacyInventory.medicine_id)
        .join(Pharmacy, PharmacyInventory.pharmacy_id == Pharmacy.pharmacy_id)
        .join(User, User.user_id == Pharmacy.user_id)
        .where(
            Pharmacy.is_active == 1,
            User.is_active == 1,
            PharmacyInventory.stock_quantity > 0,
        )
    )

    # 2. Filter by brand_name or generic_name
    if query and query.strip():
        search_pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                Medicine.brand_name.ilike(search_pattern),
                generic_name_matches(search_pattern),
            )
        )

    rows = db.execute(stmt).all()

    # 3. Calculate Haversine distance, filter within radius_km, and sort ascending by distance
    enriched_items: list[dict] = []
    for med, inv, pharm, owner in rows:
        pharm_lat = float(pharm.latitude)
        pharm_lon = float(pharm.longitude)
        dist = calculate_haversine_distance(
            lat1=latitude,
            lon1=longitude,
            lat2=pharm_lat,
            lon2=pharm_lon,
        )

        if dist <= radius_km:
            pharmacy_dto = PharmacyInventoryResponse(
                pharmacy_id=pharm.pharmacy_id,
                pharmacy_name=pharm.pharmacy_name,
                is_verified=bool(owner.is_verified),
                license_number=pharm.license_number,
                address=pharm.address,
                latitude=pharm_lat,
                longitude=pharm_lon,
                distance_km=dist,
                inventory_id=inv.inventory_id,
                stock_quantity=inv.stock_quantity,
                batch_number=inv.batch_number,
                unit_price=inv.unit_price,
            )

            result_item = MedicineSearchResultItem(
                medicine_id=med.medicine_id,
                brand_name=med.brand_name,
                generic_name=med.generic_name,
                category=med.category,
                formulation_strength=med.formulation_strength,
                is_scheduled_drug=bool(med.is_scheduled_drug),
                pharmacy=pharmacy_dto,
            )

            enriched_items.append({"distance": dist, "item": result_item})

    # Sort ascending by proximity distance
    enriched_items.sort(key=lambda x: x["distance"])

    # 4. Paginate
    total_matches = len(enriched_items)
    start_idx = (page - 1) * limit
    end_idx = start_idx + limit
    paginated_items = [entry["item"] for entry in enriched_items[start_idx:end_idx]]

    return MedicineSearchPaginationResponse(
        total_matches=total_matches,
        page=page,
        limit=limit,
        results=paginated_items,
    )
