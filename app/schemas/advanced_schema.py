from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class GenericSubstituteItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    substitute_medicine_id: int = Field(..., description="Substitute medicine ID")
    brand_name: str = Field(..., description="Brand name of substitute medicine")
    generic_name: str = Field(..., description="Shared generic chemical name")
    formulation_strength: str | None = Field(default=None, description="Active dosage strength")
    salt_composition: str | None = Field(default=None, description="Chemical salt composition")
    pharmacy_id: int = Field(..., description="Nearby stocking pharmacy identifier")
    pharmacy_name: str = Field(..., description="Pharmacy name")
    address: str = Field(..., description="Pharmacy physical address")
    distance_km: float = Field(..., description="Proximity distance in kilometers")
    stock_quantity: int = Field(..., description="Available stock quantity")
    unit_price: Decimal = Field(..., description="Unit price of the substitute")
    price_difference: Decimal = Field(..., description="Price difference relative to requested medicine")


class SubstituteSearchResponse(BaseModel):
    requested_medicine_id: int = Field(..., description="Queried medicine ID")
    requested_brand_name: str = Field(..., description="Queried brand name")
    is_in_stock_nearby: bool = Field(..., description="Whether requested medicine was found in stock within radius")
    total_substitutes_found: int = Field(..., description="Total matching substitutes found")
    substitutes: list[GenericSubstituteItem] = Field(
        default_factory=list,
        description="Ranked substitutes sorted by price ascending, then proximity",
    )


class DispenseRequest(BaseModel):
    medicine_dispensed_items: list[dict[str, int]] = Field(
        default_factory=list,
        description="Optional list of items and quantities dispensed from stock: [{'medicine_id': 1, 'quantity': 2}]",
    )


class DispenseResponse(BaseModel):
    prescription_id: int = Field(..., description="Prescription identifier")
    token_id: int = Field(..., description="Prescription token ID")
    token_hash: str = Field(..., description="Unique SHA-256 anti-tamper token")
    is_consumed: bool = Field(..., description="One-time dispensation status")
    dispensed_at: datetime = Field(..., description="Timestamp when dispensation occurred")
    dispensed_pharmacy_id: int = Field(..., description="ID of pharmacy that dispensed the medication")
    message: str = Field(..., description="Operational status message")


class StockAlertItem(BaseModel):
    inventory_id: int = Field(..., description="Inventory record ID")
    medicine_id: int = Field(..., description="Medicine catalog ID")
    brand_name: str = Field(..., description="Medicine brand name")
    generic_name: str = Field(..., description="Medicine generic name")
    batch_number: str = Field(..., description="Batch number")
    stock_quantity: int = Field(..., description="Current stock quantity")
    reorder_threshold: int = Field(..., description="Configured reorder threshold")
    expiry_date: date | None = Field(default=None, description="Stock batch expiry date")
    alert_type: str = Field(..., description="Alert category: 'EXPIRING_SOON', 'LOW_STOCK', or 'CRITICAL_BOTH'")


class PharmacyAlertsResponse(BaseModel):
    pharmacy_id: int = Field(..., description="Pharmacy ID")
    expiring_soon_count: int = Field(..., description="Total batches expiring within 30 days")
    low_stock_count: int = Field(..., description="Total medicines at or below reorder threshold")
    alerts: list[StockAlertItem] = Field(
        default_factory=list,
        description="List of inventory batches flagged with risk alerts",
    )
