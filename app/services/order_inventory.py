from collections import defaultdict

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.medicine import PharmacyInventory


def apply_reserved_inventory_deltas(
    db: Session,
    pharmacy_id: int,
    quantity_deltas: dict[int, int],
) -> None:
    deltas = {medicine_id: delta for medicine_id, delta in quantity_deltas.items() if delta}
    if not deltas:
        return

    rows = db.execute(
        select(PharmacyInventory)
        .where(
            PharmacyInventory.pharmacy_id == pharmacy_id,
            PharmacyInventory.medicine_id.in_(deltas),
        )
        .order_by(PharmacyInventory.inventory_id)
        .with_for_update()
    ).scalars().all()
    inventory_by_medicine: dict[int, list[PharmacyInventory]] = defaultdict(list)
    for row in rows:
        inventory_by_medicine[row.medicine_id].append(row)

    for medicine_id, delta in deltas.items():
        stock_rows = inventory_by_medicine.get(medicine_id, [])
        if not stock_rows:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Inventory for medicine {medicine_id} is no longer available at this pharmacy.",
            )
        available = sum(row.stock_quantity for row in stock_rows)
        if delta > available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Only {available} units of medicine {medicine_id} are available.",
            )

    # Orders store medicine quantities, not batch IDs, so restore released units to
    # the first stock row and reserve increases across rows in inventory order.
    for medicine_id, delta in deltas.items():
        stock_rows = inventory_by_medicine[medicine_id]
        if delta < 0:
            stock_rows[0].stock_quantity += -delta
            continue

        remaining = delta
        for row in stock_rows:
            reserved = min(row.stock_quantity, remaining)
            row.stock_quantity -= reserved
            remaining -= reserved
            if remaining == 0:
                break
