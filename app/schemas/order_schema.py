from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class DeliveryAddressRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    address_line1: str = Field(..., min_length=1, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str = Field(..., min_length=1, max_length=100)
    state: str = Field(..., min_length=1, max_length=100)
    postal_code: str = Field(..., min_length=3, max_length=20)


class OrderItemCreateRequest(BaseModel):
    medicine_id: int = Field(..., gt=0, description="Target medicine identifier")
    quantity: int = Field(..., gt=0, description="Quantity requested must be greater than zero")


class OrderCreateRequest(BaseModel):
    pharmacy_id: int = Field(..., gt=0, description="Selected fulfillment pharmacy identifier")
    fulfillment_type: Literal["PICKUP", "DELIVERY"] = Field(
        default="PICKUP",
        description="Whether the order will be collected at the pharmacy or delivered",
    )
    delivery_address: DeliveryAddressRequest | None = Field(
        default=None,
        description="Required destination for delivery orders",
    )
    prescription_id: int | None = Field(
        default=None,
        description="Prescription ID required if any item in cart is a scheduled drug",
    )
    items: list[OrderItemCreateRequest] = Field(
        ...,
        min_length=1,
        description="List of order items to purchase (at least one item required)",
    )

    @model_validator(mode="after")
    def require_delivery_address(self) -> "OrderCreateRequest":
        if self.fulfillment_type == "DELIVERY" and self.delivery_address is None:
            raise ValueError("A delivery address is required for delivery orders.")
        return self


class OrderEditRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    fulfillment_type: Literal["PICKUP", "DELIVERY"]
    delivery_address: str | None = Field(default=None, max_length=1000)
    prescription_id: int | None = Field(default=None, gt=0)
    items: list[OrderItemCreateRequest] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_order_changes(self) -> "OrderEditRequest":
        if self.fulfillment_type == "DELIVERY" and not self.delivery_address:
            raise ValueError("A delivery address is required for delivery orders.")
        medicine_ids = [item.medicine_id for item in self.items]
        if len(medicine_ids) != len(set(medicine_ids)):
            raise ValueError("Each medicine may only appear once in an order.")
        return self


class OrderAvailableMedicineResponse(BaseModel):
    medicine_id: int
    brand_name: str
    generic_name: str
    formulation_strength: str | None
    is_scheduled_drug: bool
    unit_price: Decimal
    stock_quantity: int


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
    fulfillment_type: Literal["PICKUP", "DELIVERY"] = Field(default="PICKUP")
    delivery_recipient_name: str | None = None
    delivery_recipient_phone: str | None = None
    delivery_address: str | None = None
    total_amount: Decimal = Field(..., description="Total order amount")
    order_status: str = Field(..., description="Current status of the order")
    created_at: datetime = Field(..., description="Order timestamp")
    items: list[OrderItemResponse] = Field(
        default_factory=list,
        description="Line items of the order",
    )


class OrderStatusUpdateRequest(BaseModel):
    status: Literal[
        "READY_FOR_PICKUP",
        "OUT_FOR_DELIVERY",
        "COMPLETED",
        "DELIVERED",
        "CANCELLED",
    ] = Field(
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
