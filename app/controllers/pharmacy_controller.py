from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_, select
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
    InventoryImportResponse,
    InventoryImportMedicineProposal,
    InventoryUpsertRequest,
    InventoryUpsertResponse,
    PharmacyMedicineCatalogItem,
)
from app.services.inventory_import import (
    MAX_IMPORT_BYTES,
    InventoryImportRow,
    parse_inventory_file,
)
from app.services.order_inventory import apply_reserved_inventory_deltas
from app.services.medicine_catalog import (
    create_medicine,
    generic_name_matches,
    medicine_catalog_load_options,
    normalize_medicine_name,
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
    "/inventory",
    response_model=list[InventoryItemResponse],
    status_code=status.HTTP_200_OK,
    summary="List inventory for the logged-in pharmacy",
)
def get_inventory(
    current_user: User = Depends(require_role(["PHARMACY"])),
    db: Session = Depends(get_db),
) -> list[InventoryItemResponse]:
    pharmacy = _get_pharmacy_profile(current_user, db)
    stmt = (
        select(PharmacyInventory)
        .options(selectinload(PharmacyInventory.medicine))
        .where(PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id)
        .order_by(PharmacyInventory.inventory_id)
    )
    items = db.execute(stmt).scalars().all()
    return [
        InventoryItemResponse(
            inventory_id=item.inventory_id,
            pharmacy_id=item.pharmacy_id,
            medicine_id=item.medicine_id,
            batch_number=item.batch_number,
            stock_quantity=item.stock_quantity,
            unit_price=item.unit_price,
            expiry_date=item.expiry_date,
            reorder_threshold=item.reorder_threshold,
            brand_name=item.medicine.brand_name if item.medicine else None,
            generic_name=item.medicine.generic_name if item.medicine else None,
            formulation_strength=item.medicine.formulation_strength if item.medicine else None,
            updated_at=item.updated_at,
        )
        for item in items
    ]


@router.get(
    "/inventory/medicines",
    response_model=list[PharmacyMedicineCatalogItem],
    status_code=status.HTTP_200_OK,
    summary="Search the medicine catalog for the logged-in pharmacy",
)
def search_inventory_medicines(
    query: str = Query(default="", max_length=150),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_role(["PHARMACY"])),
    db: Session = Depends(get_db),
) -> list[PharmacyMedicineCatalogItem]:
    _get_pharmacy_profile(current_user, db)
    stmt = select(Medicine)
    if query.strip():
        search_pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            Medicine.brand_name.ilike(search_pattern)
            | generic_name_matches(search_pattern)
        )
    medicines = db.execute(
        stmt.options(*medicine_catalog_load_options())
        .order_by(Medicine.brand_name, Medicine.medicine_id)
        .limit(limit)
    ).scalars()
    return [
        PharmacyMedicineCatalogItem(
            medicine_id=medicine.medicine_id,
            brand_name=medicine.brand_name,
            generic_name=medicine.generic_name,
            formulation_strength=medicine.formulation_strength,
        )
        for medicine in medicines
    ]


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
        if item.inventory_id is not None:
            inv_stmt = select(PharmacyInventory).where(
                PharmacyInventory.inventory_id == item.inventory_id,
                PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id,
            )
        else:
            inv_stmt = select(PharmacyInventory).where(
                PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id,
                PharmacyInventory.medicine_id == item.medicine_id,
                PharmacyInventory.batch_number == item.batch_number.strip(),
            )
        existing_inv = db.execute(inv_stmt).scalar_one_or_none()

        if item.inventory_id is not None and (
            existing_inv is None or existing_inv.medicine_id != item.medicine_id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Inventory item {item.inventory_id} not found for this pharmacy and medicine",
            )

        duplicate_stmt = select(PharmacyInventory.inventory_id).where(
            PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id,
            PharmacyInventory.medicine_id == item.medicine_id,
            PharmacyInventory.batch_number == item.batch_number.strip(),
        )
        if existing_inv:
            duplicate_stmt = duplicate_stmt.where(
                PharmacyInventory.inventory_id != existing_inv.inventory_id
            )
        if db.execute(duplicate_stmt).scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Batch '{item.batch_number.strip()}' already exists for this medicine",
            )

        if existing_inv:
            existing_inv.stock_quantity = item.stock_quantity
            existing_inv.batch_number = item.batch_number.strip()
            existing_inv.unit_price = item.unit_price
            if "expiry_date" in item.model_fields_set:
                existing_inv.expiry_date = item.expiry_date
            if item.reorder_threshold is not None:
                existing_inv.reorder_threshold = item.reorder_threshold
            existing_inv.updated_at = now
            upserted_records.append(existing_inv)
        else:
            new_inv = PharmacyInventory(
                pharmacy_id=pharmacy.pharmacy_id,
                medicine_id=item.medicine_id,
                batch_number=item.batch_number.strip(),
                stock_quantity=item.stock_quantity,
                unit_price=item.unit_price,
                expiry_date=item.expiry_date,
                reorder_threshold=(
                    item.reorder_threshold if item.reorder_threshold is not None else 10
                ),
                updated_at=now,
            )
            db.add(new_inv)
            upserted_records.append(new_inv)

    db.commit()
    for inv in upserted_records:
        db.refresh(inv)

    return InventoryUpsertResponse(
        message=f"Successfully upserted {len(upserted_records)} inventory item(s)",
        updated_items=[
            InventoryItemResponse(
                inventory_id=inv.inventory_id,
                pharmacy_id=inv.pharmacy_id,
                medicine_id=inv.medicine_id,
                batch_number=inv.batch_number,
                stock_quantity=inv.stock_quantity,
                unit_price=inv.unit_price,
                expiry_date=inv.expiry_date,
                reorder_threshold=inv.reorder_threshold,
                brand_name=inv.medicine.brand_name if inv.medicine else None,
                generic_name=inv.medicine.generic_name if inv.medicine else None,
                formulation_strength=inv.medicine.formulation_strength if inv.medicine else None,
                updated_at=inv.updated_at,
            )
            for inv in upserted_records
        ],
    )


@router.post(
    "/inventory/import",
    response_model=InventoryImportResponse,
    status_code=status.HTTP_200_OK,
    summary="Import inventory updates from a CSV or XLSX file",
)
def import_inventory(
    file: UploadFile = File(...),
    confirm_new_medicines: bool = Form(default=False),
    current_user: User = Depends(require_role(["PHARMACY"])),
    db: Session = Depends(get_db),
) -> InventoryImportResponse:
    pharmacy = _get_pharmacy_profile(current_user, db)
    filename = file.filename or ""
    try:
        rows = parse_inventory_file(filename, file.file.read(MAX_IMPORT_BYTES + 1))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    medicines = db.scalars(
        select(Medicine).options(*medicine_catalog_load_options())
    ).all()
    catalog: dict[str, list[Medicine]] = {}
    for medicine in medicines:
        for name in (medicine.brand_name, medicine.generic_name):
            catalog.setdefault(normalize_medicine_name(name), []).append(medicine)

    prepared: list[tuple[InventoryImportRow, Medicine | None, tuple[str, ...]]] = []
    proposed_medicines: dict[tuple[str, ...], dict[str, object]] = {}
    seen_batches: set[tuple[str, ...]] = set()
    row_errors: list[str] = []
    for row in rows:
        medicine = None
        is_ambiguous = False
        search_names = [row.medicine_name]
        if row.generic_name and (
            normalize_medicine_name(row.generic_name)
            != normalize_medicine_name(row.medicine_name)
        ):
            search_names.append(row.generic_name)
        for search_name in search_names:
            matches = list({
                candidate.medicine_id: candidate
                for candidate in catalog.get(normalize_medicine_name(search_name), [])
            }.values())
            if row.strength:
                matches = [
                    candidate for candidate in matches
                    if candidate.formulation_strength
                    and normalize_medicine_name(candidate.formulation_strength)
                    == normalize_medicine_name(row.strength)
                ]
            if len(matches) == 1:
                medicine = matches[0]
                break
            if len(matches) > 1:
                is_ambiguous = True

        if medicine is not None:
            identity = ("catalog", str(medicine.medicine_id))
        elif is_ambiguous:
            row_errors.append(
                f"Row {row.row_number}: medicine match is ambiguous; include its strength."
            )
            continue
        else:
            if not row.generic_name or not row.category or row.is_scheduled_drug is None:
                row_errors.append(
                    f"Row {row.row_number}: {row.medicine_name} is not in the catalog and "
                    "needs generic_name, therapeutic_class, and rx_required values in the upload "
                    "before it can be reviewed and added."
                )
                continue
            identity = (
                "new",
                row.medicine_name.strip().casefold(),
                row.generic_name.strip().casefold(),
                (row.strength or "").strip().casefold(),
            )
            proposal = {
                "brand_name": row.medicine_name,
                "generic_name": row.generic_name,
                "formulation_strength": row.strength,
                "category": row.category,
                "is_scheduled_drug": row.is_scheduled_drug,
            }
            existing_proposal = proposed_medicines.get(identity[1:])
            if existing_proposal is not None and existing_proposal != proposal:
                row_errors.append(
                    f"Row {row.row_number}: catalog details conflict with another row for {row.medicine_name}."
                )
                continue
            proposed_medicines[identity[1:]] = proposal

        batch_key = identity + (row.batch_number.strip().casefold(),)
        if batch_key in seen_batches:
            row_errors.append(f"Row {row.row_number}: duplicate medicine and batch in the uploaded file.")
            continue
        seen_batches.add(batch_key)
        prepared.append((row, medicine, identity))

    if row_errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="; ".join(row_errors[:20]),
        )

    medicine_ids = {
        medicine.medicine_id
        for _, medicine, _ in prepared
        if medicine is not None
    }
    existing_rows = (
        db.scalars(
            select(PharmacyInventory).where(
                PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id,
                PharmacyInventory.medicine_id.in_(medicine_ids),
            )
        ).all()
        if medicine_ids
        else []
    )
    existing_by_batch = {
        (item.medicine_id, item.batch_number): item
        for item in existing_rows
    }

    row_errors = []
    for row, medicine, _ in prepared:
        existing = (
            existing_by_batch.get((medicine.medicine_id, row.batch_number.strip()))
            if medicine is not None
            else None
        )
        if existing is None and (row.stock_quantity is None or row.unit_price is None):
            row_errors.append(
                f"Row {row.row_number}: new batches require stock_quantity and unit_price."
            )
        elif existing is not None and (
            row.stock_quantity is None
            and row.unit_price is None
            and row.expiry_date is None
            and row.reorder_threshold is None
        ):
            row_errors.append(f"Row {row.row_number}: no inventory fields were provided to update.")
    if row_errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="; ".join(row_errors[:20]),
        )

    if proposed_medicines and not confirm_new_medicines:
        return InventoryImportResponse(
            imported_count=0,
            created_count=0,
            updated_count=0,
            requires_confirmation=True,
            new_medicines=[
                InventoryImportMedicineProposal(**proposal)
                for proposal in proposed_medicines.values()
            ],
            message=(
                f"{len(proposed_medicines)} medicine(s) are missing from the shared catalog. "
                "Review and accept or decline before importing."
            ),
        )

    created_medicines: dict[tuple[str, ...], Medicine] = {}
    if confirm_new_medicines:
        for identity, proposal in proposed_medicines.items():
            medicine = create_medicine(
                db,
                brand_name=str(proposal["brand_name"]),
                generic_name=str(proposal["generic_name"]),
                category=str(proposal["category"]),
                is_scheduled_drug=int(bool(proposal["is_scheduled_drug"])),
                formulation_strength=(
                    str(proposal["formulation_strength"])
                    if proposal["formulation_strength"] is not None
                    else None
                ),
            )
            created_medicines[identity] = medicine
        if created_medicines:
            db.flush()

    now = datetime.now(timezone.utc)
    created_count = 0
    updated_count = 0
    for row, medicine, identity in prepared:
        if medicine is None:
            medicine = created_medicines[identity[1:]]
        key = (medicine.medicine_id, row.batch_number.strip())
        inventory = existing_by_batch.get(key)
        if inventory is None:
            assert row.stock_quantity is not None
            assert row.unit_price is not None
            inventory = PharmacyInventory(
                pharmacy_id=pharmacy.pharmacy_id,
                medicine_id=medicine.medicine_id,
                batch_number=row.batch_number.strip(),
                stock_quantity=row.stock_quantity,
                unit_price=row.unit_price,
                expiry_date=row.expiry_date,
                reorder_threshold=row.reorder_threshold if row.reorder_threshold is not None else 10,
                updated_at=now,
            )
            db.add(inventory)
            existing_by_batch[key] = inventory
            created_count += 1
        else:
            if row.stock_quantity is not None:
                inventory.stock_quantity = row.stock_quantity
            if row.unit_price is not None:
                inventory.unit_price = row.unit_price
            if row.expiry_date is not None:
                inventory.expiry_date = row.expiry_date
            if row.reorder_threshold is not None:
                inventory.reorder_threshold = row.reorder_threshold
            inventory.updated_at = now
            updated_count += 1

    db.commit()
    return InventoryImportResponse(
        imported_count=len(prepared),
        created_count=created_count,
        updated_count=updated_count,
        requires_confirmation=False,
        message=f"Imported {len(prepared)} inventory row(s): {created_count} added, {updated_count} updated.",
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
        description="Filter by status (PLACED, READY_FOR_PICKUP, OUT_FOR_DELIVERY, COMPLETED, DELIVERED, CANCELLED)",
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
                fulfillment_type=ord_obj.fulfillment_type,
                delivery_recipient_name=ord_obj.delivery_recipient_name,
                delivery_recipient_phone=ord_obj.delivery_recipient_phone,
                delivery_address=ord_obj.delivery_address,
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
    summary="Advance pickup or delivery orders through their fulfillment status",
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
        .with_for_update()
    )
    order_obj = db.execute(stmt).scalar_one_or_none()
    if not order_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found at your pharmacy",
        )

    allowed_next_status = {
        "PICKUP": {
            "PLACED": "READY_FOR_PICKUP",
            "READY_FOR_PICKUP": "COMPLETED",
        },
        "DELIVERY": {
            "PLACED": "OUT_FOR_DELIVERY",
            "OUT_FOR_DELIVERY": "DELIVERED",
        },
    }
    if status_in.status == "CANCELLED":
        if order_obj.order_status != "PLACED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Orders can only be cancelled before pharmacy fulfillment starts.",
            )
        quantity_deltas: dict[int, int] = {}
        for item in order_obj.items:
            quantity_deltas[item.medicine_id] = (
                quantity_deltas.get(item.medicine_id, 0) - item.quantity
            )
        apply_reserved_inventory_deltas(db, order_obj.pharmacy_id, quantity_deltas)
    elif allowed_next_status.get(order_obj.fulfillment_type, {}).get(
        order_obj.order_status
    ) != status_in.status:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order {order_id} cannot move from {order_obj.order_status} to {status_in.status} for {order_obj.fulfillment_type.lower()} fulfillment.",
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
        fulfillment_type=order_obj.fulfillment_type,
        delivery_recipient_name=order_obj.delivery_recipient_name,
        delivery_recipient_phone=order_obj.delivery_recipient_phone,
        delivery_address=order_obj.delivery_address,
        total_amount=order_obj.total_amount,
        order_status=order_obj.order_status,
        created_at=order_obj.created_at,
        items=item_responses,
    )
