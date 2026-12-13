from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class InventoryUpsertItemRequest(BaseModel):
    inventory_id: int | None = Field(default=None, gt=0, description="Existing inventory row to update")
    medicine_id: int = Field(..., gt=0, description="Medicine ID in catalog")
    batch_number: str = Field(..., min_length=1, max_length=50, description="Batch number", examples=["BATCH-2026-X1"])
    stock_quantity: int = Field(..., ge=0, description="Available stock units")
    unit_price: Decimal = Field(..., ge=0, description="Selling price per unit", examples=["15.50"])
    expiry_date: date | None = Field(default=None, description="Batch expiry date")


class InventoryUpsertRequest(BaseModel):
    inventory: list[InventoryUpsertItemRequest] = Field(
        ...,
        min_length=1,
        description="List of medicine batches to upsert into pharmacy inventory",
    )


class InventoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    inventory_id: int = Field(..., description="Unique inventory record ID")
    pharmacy_id: int = Field(..., description="Pharmacy ID")
    medicine_id: int = Field(..., description="Medicine ID")
    batch_number: str = Field(..., description="Batch number")
    stock_quantity: int = Field(..., description="Current stock quantity")
    unit_price: Decimal = Field(..., description="Unit price")
    expiry_date: date | None = Field(default=None, description="Batch expiry date")
    reorder_threshold: int = Field(default=10, description="Low-stock alert threshold")
    brand_name: str | None = Field(default=None, description="Medicine brand name")
    generic_name: str | None = Field(default=None, description="Medicine generic name")
    formulation_strength: str | None = Field(default=None, description="Medicine strength")
    updated_at: datetime = Field(..., description="Last stock update timestamp")


class InventoryUpsertResponse(BaseModel):
    message: str = Field(..., description="Status summary message")
    updated_items: list[InventoryItemResponse] = Field(
        default_factory=list,
        description="List of upserted inventory records",
    )
