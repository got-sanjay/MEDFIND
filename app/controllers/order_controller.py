from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import require_role
from app.database import get_db
from app.models.medicine import Medicine, Pharmacy, PharmacyInventory
from app.models.order import Order, OrderItem, Prescription
from app.models.user import User
from app.schemas.order_schema import (
    OrderAvailableMedicineResponse,
    OrderCreateRequest,
    OrderEditRequest,
    OrderItemResponse,
    OrderPaginationResponse,
    OrderResponse,
)
from app.services.medicine_catalog import generic_name_matches, medicine_catalog_load_options
from app.services.order_inventory import apply_reserved_inventory_deltas
from app.services.safety_service import check_drug_interactions

router = APIRouter(prefix="/orders", tags=["Orders"])


def _validate_prescription(
    medicine_ids: list[int],
    medicines_map: dict[int, Medicine],
    prescription_id: int | None,
    current_user: User,
    db: Session,
) -> None:
    has_scheduled_drugs = any(
        medicines_map[medicine_id].is_scheduled_drug == 1 for medicine_id in medicine_ids
    )
    if not has_scheduled_drugs:
        return
    if not prescription_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="One or more items in the order are scheduled drugs requiring a prescription. Please provide a valid 'prescription_id'.",
        )

    prescription_stmt = (
        select(Prescription)
        .options(selectinload(Prescription.verification_logs))
        .where(Prescription.prescription_id == prescription_id)
    )
    prescription = db.execute(prescription_stmt).scalar_one_or_none()
    if not prescription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prescription with ID {prescription_id} not found",
        )
    if prescription.patient_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to use this prescription",
        )

    is_approved_by_doctor = any(
        log.status == "APPROVED" for log in prescription.verification_logs
    )
    if not is_approved_by_doctor and prescription.cv_verification_status != "PASSED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Scheduled drug order rejected: prescription verification status is not 'APPROVED'.",
        )


def _order_response(order_obj: Order) -> OrderResponse:
    return OrderResponse(
        order_id=order_obj.order_id,
        patient_id=order_obj.patient_id,
        pharmacy_id=order_obj.pharmacy_id,
        prescription_id=order_obj.prescription_id,
        fulfillment_type=order_obj.fulfillment_type,
        delivery_recipient_name=order_obj.delivery_recipient_name,
        delivery_recipient_phone=order_obj.delivery_recipient_phone,
        delivery_address=order_obj.delivery_address,
        total_amount=order_obj.total_amount,
        order_status=order_obj.order_status,
        created_at=order_obj.created_at,
        items=[
            OrderItemResponse(
                order_item_id=item.order_item_id,
                medicine_id=item.medicine_id,
                medicine_name=item.medicine.brand_name if item.medicine else None,
                quantity=item.quantity,
                price_at_booking=item.price_at_booking,
                subtotal=item.price_at_booking * item.quantity,
            )
            for item in order_obj.items
        ],
    )


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new pharmacy order with DDI safety check, atomic stock deduction, and scheduled drug verification",
)
def create_order(
    order_in: OrderCreateRequest,
    x_idempotency_key: Annotated[
        str | None,
        Header(
            description="Optional unique request token preventing duplicate order submissions",
            examples=["idem-uuid-98765"],
        ),
    ] = None,
    x_doctor_override: Annotated[
        bool,
        Header(
            description="Header flag authorizing clinical override of drug-drug interaction warnings",
        ),
    ] = False,
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> OrderResponse:
    # 1. Verify pharmacy existence and active status
    pharmacy_stmt = select(Pharmacy).where(
        Pharmacy.pharmacy_id == order_in.pharmacy_id,
        Pharmacy.is_active == 1,
    )
    pharmacy = db.execute(pharmacy_stmt).scalar_one_or_none()
    if not pharmacy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pharmacy with ID {order_in.pharmacy_id} not found or inactive",
        )

    # 2. Extract requested medicine IDs and check catalogue
    requested_medicine_ids = [item.medicine_id for item in order_in.items]
    medicines_stmt = select(Medicine).where(Medicine.medicine_id.in_(requested_medicine_ids))
    medicines = db.execute(medicines_stmt).scalars().all()
    medicines_map = {m.medicine_id: m for m in medicines}

    missing_medicine_ids = set(requested_medicine_ids) - set(medicines_map.keys())
    if missing_medicine_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicines not found in catalogue: {list(missing_medicine_ids)}",
        )

    # 3. Drug-Drug Interaction (DDI) & Clinical Safety Check
    check_drug_interactions(
        medicine_ids=requested_medicine_ids,
        db=db,
        allow_doctor_override=x_doctor_override,
    )

    # 4. Scheduled drug enforcement: block ordering without an approved prescription.
    _validate_prescription(
        requested_medicine_ids,
        medicines_map,
        order_in.prescription_id,
        current_user,
        db,
    )

    delivery_address = order_in.delivery_address
    formatted_delivery_address = None
    if order_in.fulfillment_type == "DELIVERY":
        if delivery_address is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A delivery address is required for delivery orders.",
            )
        formatted_delivery_address = ", ".join(
            part
            for part in (
                delivery_address.address_line1,
                delivery_address.address_line2,
                delivery_address.city,
                delivery_address.state,
                delivery_address.postal_code,
            )
            if part
        )

    # 5. Atomically query and lock stock availability using SELECT ... FOR UPDATE
    inv_stmt = (
        select(PharmacyInventory)
        .where(
            PharmacyInventory.pharmacy_id == order_in.pharmacy_id,
            PharmacyInventory.medicine_id.in_(requested_medicine_ids),
        )
        .with_for_update()
    )
    inventory_items = db.execute(inv_stmt).scalars().all()
    inventory_map: dict[int, PharmacyInventory] = {
        item.medicine_id: item for item in inventory_items
    }

    # Validate stock sufficiency
    for item in order_in.items:
        inv = inventory_map.get(item.medicine_id)
        med_name = medicines_map[item.medicine_id].brand_name
        if not inv or inv.stock_quantity < item.quantity:
            avail = inv.stock_quantity if inv else 0
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient inventory for '{med_name}'. Requested: {item.quantity}, Available: {avail}",
            )

    # 6. Atomically deduct inventory, calculate totals, create Order and OrderItems
    total_amount = Decimal("0.00")
    order_items_to_create: list[OrderItem] = []
    order_items_response: list[OrderItemResponse] = []

    new_order = Order(
        patient_id=current_user.user_id,
        pharmacy_id=order_in.pharmacy_id,
        prescription_id=order_in.prescription_id,
        total_amount=Decimal("0.00"),
        order_status="PLACED",
        fulfillment_type=order_in.fulfillment_type,
        delivery_recipient_name=current_user.name if formatted_delivery_address else None,
        delivery_recipient_phone=current_user.phone_number if formatted_delivery_address else None,
        delivery_address=formatted_delivery_address,
    )
    db.add(new_order)
    db.flush()

    for item in order_in.items:
        inv = inventory_map[item.medicine_id]
        medicine = medicines_map[item.medicine_id]

        inv.stock_quantity -= item.quantity

        unit_price = Decimal(str(inv.unit_price))
        subtotal = unit_price * Decimal(item.quantity)
        total_amount += subtotal

        order_item = OrderItem(
            order_id=new_order.order_id,
            medicine_id=item.medicine_id,
            quantity=item.quantity,
            price_at_booking=unit_price,
        )
        order_items_to_create.append(order_item)

        order_items_response.append(
            OrderItemResponse(
                order_item_id=0,
                medicine_id=item.medicine_id,
                medicine_name=medicine.brand_name,
                quantity=item.quantity,
                price_at_booking=unit_price,
                subtotal=subtotal,
            )
        )

    new_order.total_amount = total_amount
    db.add_all(order_items_to_create)
    db.commit()
    db.refresh(new_order)

    for resp_item, created_item in zip(order_items_response, order_items_to_create, strict=False):
        resp_item.order_item_id = created_item.order_item_id

    return OrderResponse(
        order_id=new_order.order_id,
        patient_id=new_order.patient_id,
        pharmacy_id=new_order.pharmacy_id,
        prescription_id=new_order.prescription_id,
        fulfillment_type=new_order.fulfillment_type,
        delivery_recipient_name=new_order.delivery_recipient_name,
        delivery_recipient_phone=new_order.delivery_recipient_phone,
        delivery_address=new_order.delivery_address,
        total_amount=new_order.total_amount,
        order_status=new_order.order_status,
        created_at=new_order.created_at,
        items=order_items_response,
    )


@router.get(
    "",
    response_model=OrderPaginationResponse,
    status_code=status.HTTP_200_OK,
    summary="List all personal orders for authenticated patient",
)
def get_patient_orders(
    page: int = 1,
    limit: int = 20,
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> OrderPaginationResponse:
    stmt = (
        select(Order)
        .options(
            selectinload(Order.items).selectinload(Order.items.property.mapper.class_.medicine)
        )
        .where(Order.patient_id == current_user.user_id)
        .order_by(Order.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    orders = db.execute(stmt).scalars().all()

    count_stmt = select(Order.order_id).where(Order.patient_id == current_user.user_id)
    total_orders = len(db.execute(count_stmt).scalars().all())

    results: list[OrderResponse] = []
    for ord_obj in orders:
        items = [
            OrderItemResponse(
                order_item_id=i.order_item_id,
                medicine_id=i.medicine_id,
                medicine_name=i.medicine.brand_name if i.medicine else None,
                quantity=i.quantity,
                price_at_booking=i.price_at_booking,
                subtotal=i.price_at_booking * i.quantity,
            )
            for i in ord_obj.items
        ]
        results.append(
            OrderResponse(
                order_id=ord_obj.order_id,
                patient_id=ord_obj.patient_id,
                pharmacy_id=ord_obj.pharmacy_id,
                prescription_id=ord_obj.prescription_id,
                fulfillment_type=ord_obj.fulfillment_type,
                delivery_recipient_name=ord_obj.delivery_recipient_name,
                delivery_recipient_phone=ord_obj.delivery_recipient_phone,
                delivery_address=ord_obj.delivery_address,
                total_amount=ord_obj.total_amount,
                order_status=ord_obj.order_status,
                created_at=ord_obj.created_at,
                items=items,
            )
        )

    return OrderPaginationResponse(
        total_orders=total_orders,
        page=page,
        limit=limit,
        results=results,
    )


@router.get(
    "/{order_id}/available-medicines",
    response_model=list[OrderAvailableMedicineResponse],
    status_code=status.HTTP_200_OK,
    summary="List additional medicines stocked by the order's pharmacy",
)
def get_order_available_medicines(
    order_id: int,
    query: str | None = Query(default=None, max_length=150),
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> list[OrderAvailableMedicineResponse]:
    order_obj = db.execute(
        select(Order).where(
            Order.order_id == order_id,
            Order.patient_id == current_user.user_id,
        )
    ).scalar_one_or_none()
    if not order_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found",
        )
    if order_obj.order_status != "PLACED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Additional medicines can only be added while the order status is PLACED.",
        )

    existing_medicine_ids = select(OrderItem.medicine_id).where(
        OrderItem.order_id == order_obj.order_id
    )
    stmt = (
        select(PharmacyInventory, Medicine)
        .options(*medicine_catalog_load_options())
        .join(Medicine, Medicine.medicine_id == PharmacyInventory.medicine_id)
        .where(
            PharmacyInventory.pharmacy_id == order_obj.pharmacy_id,
            PharmacyInventory.stock_quantity > 0,
            Medicine.medicine_id.not_in(existing_medicine_ids),
        )
        .order_by(Medicine.brand_name, PharmacyInventory.inventory_id)
    )
    if query and query.strip():
        search_pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                Medicine.brand_name.ilike(search_pattern),
                generic_name_matches(search_pattern),
            )
        )

    results: dict[int, OrderAvailableMedicineResponse] = {}
    for inventory, medicine in db.execute(stmt).all():
        if medicine.medicine_id in results:
            continue
        results[medicine.medicine_id] = OrderAvailableMedicineResponse(
            medicine_id=medicine.medicine_id,
            brand_name=medicine.brand_name,
            generic_name=medicine.generic_name,
            formulation_strength=medicine.formulation_strength,
            is_scheduled_drug=bool(medicine.is_scheduled_drug),
            unit_price=inventory.unit_price,
            stock_quantity=inventory.stock_quantity,
        )
    return list(results.values())


@router.put(
    "/{order_id}",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Edit a personal order before pharmacy fulfillment starts",
)
def edit_patient_order(
    order_id: int,
    order_in: OrderEditRequest,
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> OrderResponse:
    order_obj = db.execute(
        select(Order)
        .options(selectinload(Order.items).selectinload(OrderItem.medicine))
        .where(
            Order.order_id == order_id,
            Order.patient_id == current_user.user_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if not order_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found",
        )
    if order_obj.order_status != "PLACED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Orders can only be edited while their status is PLACED.",
        )

    existing_items = {item.medicine_id: item for item in order_obj.items}
    requested_ids = [item.medicine_id for item in order_in.items]
    new_ids = set(requested_ids) - set(existing_items)

    medicines = db.execute(
        select(Medicine).where(Medicine.medicine_id.in_(requested_ids))
    ).scalars().all()
    medicines_map = {medicine.medicine_id: medicine for medicine in medicines}
    if len(medicines_map) != len(requested_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more medicines in this order are no longer available.",
        )

    requested_quantities = {item.medicine_id: item.quantity for item in order_in.items}
    new_item_prices: dict[int, Decimal] = {}
    if new_ids:
        new_inventory_rows = db.execute(
            select(PharmacyInventory)
            .where(
                PharmacyInventory.pharmacy_id == order_obj.pharmacy_id,
                PharmacyInventory.medicine_id.in_(new_ids),
                PharmacyInventory.stock_quantity > 0,
            )
            .order_by(PharmacyInventory.inventory_id)
            .with_for_update()
        ).scalars().all()
        available_batches: dict[int, list[PharmacyInventory]] = {}
        for inventory in new_inventory_rows:
            available_batches.setdefault(inventory.medicine_id, []).append(inventory)
        for medicine_id in new_ids:
            batches = available_batches.get(medicine_id, [])
            if not batches:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"{medicines_map[medicine_id].brand_name} is no longer in stock at this pharmacy.",
                )
            if requested_quantities[medicine_id] > batches[0].stock_quantity:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Only {batches[0].stock_quantity} units of "
                        f"{medicines_map[medicine_id].brand_name} are available at this price."
                    ),
                )
            new_item_prices[medicine_id] = Decimal(str(batches[0].unit_price))

        check_drug_interactions(
            medicine_ids=requested_ids,
            db=db,
            allow_doctor_override=False,
        )

    _validate_prescription(
        requested_ids,
        medicines_map,
        order_in.prescription_id,
        current_user,
        db,
    )

    quantity_deltas = {
        medicine_id: requested_quantities.get(medicine_id, 0) - item.quantity
        for medicine_id, item in existing_items.items()
    }
    quantity_deltas.update({
        medicine_id: requested_quantities[medicine_id] for medicine_id in new_ids
    })
    apply_reserved_inventory_deltas(db, order_obj.pharmacy_id, quantity_deltas)

    total_amount = Decimal("0.00")
    for medicine_id, existing_item in existing_items.items():
        quantity = requested_quantities.get(medicine_id)
        if quantity is None:
            order_obj.items.remove(existing_item)
            db.delete(existing_item)
            continue
        existing_item.quantity = quantity
        total_amount += existing_item.price_at_booking * quantity

    for medicine_id in new_ids:
        new_item = OrderItem(
            medicine_id=medicine_id,
            quantity=requested_quantities[medicine_id],
            price_at_booking=new_item_prices[medicine_id],
            medicine=medicines_map[medicine_id],
        )
        order_obj.items.append(new_item)
        db.add(new_item)
        total_amount += new_item.price_at_booking * new_item.quantity

    order_obj.total_amount = total_amount
    order_obj.prescription_id = order_in.prescription_id
    order_obj.fulfillment_type = order_in.fulfillment_type
    if order_in.fulfillment_type == "DELIVERY":
        order_obj.delivery_recipient_name = current_user.name
        order_obj.delivery_recipient_phone = current_user.phone_number
        order_obj.delivery_address = order_in.delivery_address
    else:
        order_obj.delivery_recipient_name = None
        order_obj.delivery_recipient_phone = None
        order_obj.delivery_address = None

    db.commit()
    return _order_response(order_obj)


@router.delete(
    "/{order_id}",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel a personal order and restore its reserved stock",
)
def cancel_patient_order(
    order_id: int,
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> OrderResponse:
    order_obj = db.execute(
        select(Order)
        .options(selectinload(Order.items).selectinload(OrderItem.medicine))
        .where(
            Order.order_id == order_id,
            Order.patient_id == current_user.user_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if not order_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found",
        )
    if order_obj.order_status != "PLACED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Orders can only be cancelled while their status is PLACED.",
        )

    quantity_deltas: dict[int, int] = {}
    for item in order_obj.items:
        quantity_deltas[item.medicine_id] = (
            quantity_deltas.get(item.medicine_id, 0) - item.quantity
        )
    apply_reserved_inventory_deltas(db, order_obj.pharmacy_id, quantity_deltas)

    order_obj.order_status = "CANCELLED"
    db.commit()
    return _order_response(order_obj)
