from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class OrderItemCreateRequest(BaseModel):
    medicine_id: int = Field(..., gt=0, description="Target medicine identifier")
    quantity: int = Field(..., gt=0, description="Quantity requested must be greater than zero")


class OrderCreateRequest(BaseModel):
    pharmacy_id: int = Field(..., gt=0, description="Selected fulfillment pharmacy identifier")
    prescription_id: int | None = Field(
        default=None,
        description="Prescription ID required if any item in cart is a scheduled drug",
    )
    items: list[OrderItemCreateRequest] = Field(
        ...,
        min_length=1,
        description="List of order items to purchase (at least one item required)",
    )


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_item_id: int = Field(..., description="Order item ID")
    medicine_id: int = Field(..., description="Medicine ID")
    medicine_name: str | None = Field(default=None, description="Medicine brand name")
    quantity: int = Field(..., description="Purchased quantity")
    price_at_booking: Decimal = Field(..., description="Unit price locked at booking time")
    subtotal: Decimal = Field(..., description="Item subtotal amount")


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: int = Field(..., description="Unique order identifier")
    patient_id: int = Field(..., description="Patient user identifier")
    pharmacy_id: int = Field(..., description="Fulfilling pharmacy identifier")
    prescription_id: int | None = Field(default=None, description="Associated prescription ID")
    total_amount: Decimal = Field(..., description="Total order amount")
    order_status: str = Field(..., description="Current status of the order")
    created_at: datetime = Field(..., description="Order timestamp")
    items: list[OrderItemResponse] = Field(
        default_factory=list,
        description="Line items of the order",
    )


class OrderStatusUpdateRequest(BaseModel):
    status: Literal["READY_FOR_PICKUP", "COMPLETED", "CANCELLED"] = Field(
        ...,
        description="Target status update for the order",
        examples=["READY_FOR_PICKUP"],
    )


class OrderPaginationResponse(BaseModel):
    total_orders: int = Field(..., description="Total orders matching query criteria")
    page: int = Field(..., description="Current page number")
    limit: int = Field(..., description="Items per page limit")
    results: list[OrderResponse] = Field(
        ...,
        description="Paginated list of orders",
    )
