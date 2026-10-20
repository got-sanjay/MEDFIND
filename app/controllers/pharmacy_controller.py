from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import require_role
from app.database import get_db
from app.models.medicine import Medicine, Pharmacy, PharmacyInventory
from app.models.order import Order
from app.models.user import User
from app.schemas.advanced_schema import PharmacyAlertsResponse, StockAlertItem
from app.schemas.order_schema import OrderItemResponse, OrderPaginationResponse, OrderResponse, OrderStatusUpdateRequest
from app.schemas.pharmacy_schema import (
    InventoryItemResponse,
    InventoryUpsertRequest,
    InventoryUpsertResponse,
)

router = APIRouter(prefix="/pharmacies", tags=["Pharmacies"])


def _get_pharmacy_profile(current_user: User, db: Session) -> Pharmacy:
    stmt = select(Pharmacy).where(Pharmacy.user_id == current_user.user_id)
    pharmacy = db.execute(stmt).scalar_one_or_none()
    if not pharmacy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pharmacy profile not associated with this user account",
        )
    return pharmacy


@router.get(
    "/inventory/alerts",
    response_model=PharmacyAlertsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get low-stock warnings and batches expiring within the next 30 days (PHARMACY only)",
)
def get_inventory_alerts(
    current_user: User = Depends(require_role(["PHARMACY"])),
    db: Session = Depends(get_db),
) -> PharmacyAlertsResponse:
    pharmacy = _get_pharmacy_profile(current_user, db)
    today = date.today()
    thirty_days_later = today + timedelta(days=30)

    # Query all inventory items with medicine details for this pharmacy
    stmt = (
        select(PharmacyInventory)
        .options(selectinload(PharmacyInventory.medicine))
        .where(PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id)
    )
    items = db.execute(stmt).scalars().all()

    alert_items: list[StockAlertItem] = []
    expiring_count = 0
    low_stock_count = 0

    for inv in items:
        is_low_stock = inv.stock_quantity <= inv.reorder_threshold
        is_expiring = inv.expiry_date is not None and (today <= inv.expiry_date <= thirty_days_later)

        if is_low_stock or is_expiring:
            if is_low_stock and is_expiring:
                alert_type = "CRITICAL_BOTH"
                low_stock_count += 1
                expiring_count += 1
            elif is_expiring:
                alert_type = "EXPIRING_SOON"
                expiring_count += 1
            else:
                alert_type = "LOW_STOCK"
                low_stock_count += 1

            med_brand = inv.medicine.brand_name if inv.medicine else "Unknown"
            med_generic = inv.medicine.generic_name if inv.medicine else "Unknown"

            alert_items.append(
                StockAlertItem(
                    inventory_id=inv.inventory_id,
                    medicine_id=inv.medicine_id,
                    brand_name=med_brand,
                    generic_name=med_generic,
                    batch_number=inv.batch_number,
                    stock_quantity=inv.stock_quantity,
                    reorder_threshold=inv.reorder_threshold,
                    expiry_date=inv.expiry_date,
                    alert_type=alert_type,
                )
            )

    return PharmacyAlertsResponse(
        pharmacy_id=pharmacy.pharmacy_id,
        expiring_soon_count=expiring_count,
        low_stock_count=low_stock_count,
        alerts=alert_items,
    )


@router.put(
    "/inventory",
    response_model=InventoryUpsertResponse,
    status_code=status.HTTP_200_OK,
    summary="Upsert stock counts, batch numbers, and unit prices for the logged-in pharmacy",
)
def upsert_inventory(
    payload: InventoryUpsertRequest,
    current_user: User = Depends(require_role(["PHARMACY"])),
    db: Session = Depends(get_db),
) -> InventoryUpsertResponse:
    pharmacy = _get_pharmacy_profile(current_user, db)

    req_medicine_ids = [item.medicine_id for item in payload.inventory]
    meds_stmt = select(Medicine).where(Medicine.medicine_id.in_(req_medicine_ids))
    existing_meds = db.execute(meds_stmt).scalars().all()
    existing_med_ids = {m.medicine_id for m in existing_meds}

    missing_ids = set(req_medicine_ids) - existing_med_ids
    if missing_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine IDs not found in catalog: {list(missing_ids)}",
        )

    upserted_records: list[PharmacyInventory] = []
    now = datetime.now(timezone.utc)

    for item in payload.inventory:
        inv_stmt = select(PharmacyInventory).where(
            PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id,
            PharmacyInventory.medicine_id == item.medicine_id,
            PharmacyInventory.batch_number == item.batch_number.strip(),
        )
        existing_inv = db.execute(inv_stmt).scalar_one_or_none()

        if existing_inv:
            existing_inv.stock_quantity = item.stock_quantity
            existing_inv.unit_price = item.unit_price
            existing_inv.updated_at = now
            upserted_records.append(existing_inv)
        else:
            new_inv = PharmacyInventory(
                pharmacy_id=pharmacy.pharmacy_id,
                medicine_id=item.medicine_id,
                batch_number=item.batch_number.strip(),
                stock_quantity=item.stock_quantity,
                unit_price=item.unit_price,
                updated_at=now,
            )
            db.add(new_inv)
            upserted_records.append(new_inv)

    db.commit()
    for inv in upserted_records:
        db.refresh(inv)

    return InventoryUpsertResponse(
        message=f"Successfully upserted {len(upserted_records)} inventory item(s)",
        updated_items=[InventoryItemResponse.model_validate(inv) for inv in upserted_records],
    )


@router.get(
    "/orders",
    response_model=OrderPaginationResponse,
    status_code=status.HTTP_200_OK,
    summary="List all reservations/orders queued at this pharmacy",
)
def get_pharmacy_orders(
    order_status: str | None = Query(
        default=None,
        description="Filter by status (PLACED, READY_FOR_PICKUP, COMPLETED, CANCELLED)",
    ),
    page: int = Query(default=1, ge=1, description="Page number"),
    limit: int = Query(default=20, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(require_role(["PHARMACY"])),
    db: Session = Depends(get_db),
) -> OrderPaginationResponse:
    pharmacy = _get_pharmacy_profile(current_user, db)

    base_stmt = (
        select(Order)
        .options(
            selectinload(Order.items).selectinload(Order.items.property.mapper.class_.medicine)
        )
        .where(Order.pharmacy_id == pharmacy.pharmacy_id)
    )
    count_stmt = select(func.count(Order.order_id)).where(Order.pharmacy_id == pharmacy.pharmacy_id)

    if order_status:
        base_stmt = base_stmt.where(Order.order_status == order_status.upper())
        count_stmt = count_stmt.where(Order.order_status == order_status.upper())

    total_orders = db.execute(count_stmt).scalar_one()

    offset = (page - 1) * limit
    orders = (
        db.execute(
            base_stmt.order_by(Order.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        .scalars()
        .all()
    )

    response_results: list[OrderResponse] = []
    for ord_obj in orders:
        item_responses: list[OrderItemResponse] = []
        for line in ord_obj.items:
            med_name = line.medicine.brand_name if line.medicine else None
            subtotal = line.price_at_booking * line.quantity
            item_responses.append(
                OrderItemResponse(
                    order_item_id=line.order_item_id,
                    medicine_id=line.medicine_id,
                    medicine_name=med_name,
                    quantity=line.quantity,
                    price_at_booking=line.price_at_booking,
                    subtotal=subtotal,
                )
            )

        response_results.append(
            OrderResponse(
                order_id=ord_obj.order_id,
                patient_id=ord_obj.patient_id,
                pharmacy_id=ord_obj.pharmacy_id,
                prescription_id=ord_obj.prescription_id,
                total_amount=ord_obj.total_amount,
                order_status=ord_obj.order_status,
                created_at=ord_obj.created_at,
                items=item_responses,
            )
        )

    return OrderPaginationResponse(
        total_orders=total_orders,
        page=page,
        limit=limit,
        results=response_results,
    )


@router.patch(
    "/orders/{order_id}/status",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Update status of an order to READY_FOR_PICKUP or COMPLETED",
)
def update_order_status(
    order_id: int,
    status_in: OrderStatusUpdateRequest,
    current_user: User = Depends(require_role(["PHARMACY"])),
    db: Session = Depends(get_db),
) -> OrderResponse:
    pharmacy = _get_pharmacy_profile(current_user, db)

    stmt = (
        select(Order)
        .options(
            selectinload(Order.items).selectinload(Order.items.property.mapper.class_.medicine)
        )
        .where(
            Order.order_id == order_id,
            Order.pharmacy_id == pharmacy.pharmacy_id,
        )
    )
    order_obj = db.execute(stmt).scalar_one_or_none()
    if not order_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found at your pharmacy",
        )

    order_obj.order_status = status_in.status
    db.commit()
    db.refresh(order_obj)

    item_responses: list[OrderItemResponse] = []
    for line in order_obj.items:
        med_name = line.medicine.brand_name if line.medicine else None
        item_responses.append(
            OrderItemResponse(
                order_item_id=line.order_item_id,
                medicine_id=line.medicine_id,
                medicine_name=med_name,
                quantity=line.quantity,
                price_at_booking=line.price_at_booking,
                subtotal=line.price_at_booking * line.quantity,
            )
        )

    return OrderResponse(
        order_id=order_obj.order_id,
        patient_id=order_obj.patient_id,
        pharmacy_id=order_obj.pharmacy_id,
        prescription_id=order_obj.prescription_id,
        total_amount=order_obj.total_amount,
        order_status=order_obj.order_status,
        created_at=order_obj.created_at,
        items=item_responses,
    )
