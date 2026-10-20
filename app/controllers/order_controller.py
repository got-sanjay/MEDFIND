from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.security import require_role
from app.database import get_db
from app.models.medicine import Medicine, Pharmacy, PharmacyInventory
from app.models.order import Order, OrderItem, Prescription
from app.models.user import User
from app.schemas.order_schema import OrderCreateRequest, OrderItemResponse, OrderResponse

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place an order at a selected pharmacy with inventory deduction and prescription check",
)
def create_order(
    order_in: OrderCreateRequest,
    current_user: User = Depends(require_role(["PATIENT", "ADMIN"])),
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

    # 3. Check if any item is a scheduled drug requiring prescription
    has_scheduled_drugs = any(
        medicines_map[item.medicine_id].is_scheduled_drug == 1
        for item in order_in.items
    )

    if has_scheduled_drugs:
        if not order_in.prescription_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="One or more items in the order are scheduled drugs requiring a prescription. Please provide a valid 'prescription_id'.",
            )

        # Validate prescription ownership and status
        presc_stmt = (
            select(Prescription)
            .options(selectinload(Prescription.verification_logs))
            .where(Prescription.prescription_id == order_in.prescription_id)
        )
        prescription = db.execute(presc_stmt).scalar_one_or_none()

        if not prescription:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Prescription with ID {order_in.prescription_id} not found",
            )

        if prescription.patient_id != current_user.user_id and current_user.role != "ADMIN":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to use this prescription",
            )

        is_approved = any(log.status == "APPROVED" for log in prescription.verification_logs)
        if not is_approved and prescription.cv_verification_status != "PASSED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Prescription is not approved. Doctor verification or CV validation is required.",
            )

    # 4. Fetch Inventory from the selected pharmacy
    inv_stmt = select(PharmacyInventory).where(
        PharmacyInventory.pharmacy_id == order_in.pharmacy_id,
        PharmacyInventory.medicine_id.in_(requested_medicine_ids),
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
                detail=f"Insufficient stock for '{med_name}'. Requested: {item.quantity}, Available: {avail}",
            )

    # 5. Deduct inventory, calculate totals, and create order + line items
    total_amount = Decimal("0.00")
    order_items_to_create: list[OrderItem] = []
    order_items_response: list[OrderItemResponse] = []

    new_order = Order(
        patient_id=current_user.user_id,
        pharmacy_id=order_in.pharmacy_id,
        prescription_id=order_in.prescription_id,
        total_amount=Decimal("0.00"),
        order_status="PLACED",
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
        total_amount=new_order.total_amount,
        order_status=new_order.order_status,
        created_at=new_order.created_at,
        items=order_items_response,
    )
