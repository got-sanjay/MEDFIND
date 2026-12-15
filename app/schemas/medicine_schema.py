from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class MedicineCatalogSuggestion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    medicine_id: int = Field(..., description="Unique medicine identifier")
    brand_name: str = Field(..., description="Full commercial brand name")
    generic_name: str = Field(..., description="Full chemical generic name")
    formulation_strength: str | None = Field(
        default=None,
        description="Medicine formulation and strength",
    )


class PharmacyInventoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    pharmacy_id: int = Field(..., description="Unique ID of the pharmacy")
    pharmacy_name: str = Field(..., description="Commercial name of the pharmacy")
    is_verified: bool = Field(..., description="Whether the pharmacy account has been verified")
    license_number: str = Field(..., description="Pharmacy operating license number")
    address: str = Field(..., description="Physical address of the pharmacy")
    latitude: float = Field(..., description="Geographic latitude coordinate")
    longitude: float = Field(..., description="Geographic longitude coordinate")
    distance_km: float = Field(..., description="Calculated proximity distance in kilometers")
    inventory_id: int = Field(..., description="Inventory record identifier")
    stock_quantity: int = Field(..., description="Available stock quantity")
    batch_number: str = Field(..., description="Batch number of medicine in stock")
    unit_price: Decimal = Field(..., description="Unit price in local currency")


class MedicineSearchResultItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    medicine_id: int = Field(..., description="Unique medicine identifier")
    brand_name: str = Field(..., description="Commercial brand name")
    generic_name: str = Field(..., description="Chemical generic name")
    category: str = Field(..., description="Therapeutic category")
    formulation_strength: str | None = Field(
        default=None,
        description="Medicine formulation and strength",
    )
    is_scheduled_drug: bool = Field(..., description="Flag indicating if prescription is mandatory")
    pharmacy: PharmacyInventoryResponse = Field(..., description="Nearby pharmacy stocking this medicine")


class MedicineSearchPaginationResponse(BaseModel):
    total_matches: int = Field(..., description="Total available pharmacy-medicine inventory matches within radius")
    page: int = Field(..., description="Current page number")
    limit: int = Field(..., description="Items per page limit")
    results: list[MedicineSearchResultItem] = Field(
        ...,
        description="Paginated list of nearby pharmacy medicine stocks sorted ascending by distance",
    )
