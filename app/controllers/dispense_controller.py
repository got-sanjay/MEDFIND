import hashlib
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.security import require_role
from app.database import get_db
from app.models.extensions import PrescriptionToken
from app.models.medicine import Pharmacy, PharmacyInventory
from app.models.order import Prescription
from app.models.user import User
from app.schemas.advanced_schema import DispenseRequest, DispenseResponse

router = APIRouter(prefix="/prescriptions", tags=["Dispensation"])


@router.post(
    "/{prescription_id}/dispense",
    response_model=DispenseResponse,
    status_code=status.HTTP_200_OK,
    summary="One-time anti-tamper dispensation of an approved prescription (PHARMACY only)",
)
def dispense_prescription(
    prescription_id: int,
    payload: DispenseRequest,
    current_user: User = Depends(require_role(["PHARMACY"])),
    db: Session = Depends(get_db),
) -> DispenseResponse:
    # 1. Fetch pharmacy profile of current user
    pharmacy_stmt = select(Pharmacy).where(Pharmacy.user_id == current_user.user_id)
    pharmacy = db.execute(pharmacy_stmt).scalar_one_or_none()
    if not pharmacy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Authenticated pharmacy profile not found",
        )

    # 2. Fetch prescription and verify status
    presc_stmt = (
        select(Prescription)
        .options(selectinload(Prescription.verification_logs))
        .where(Prescription.prescription_id == prescription_id)
    )
    prescription = db.execute(presc_stmt).scalar_one_or_none()
    if not prescription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prescription with ID {prescription_id} not found",
        )

    # Must be verified as APPROVED
    is_approved_by_doctor = any(
        log.status == "APPROVED" for log in prescription.verification_logs
    )
    if not is_approved_by_doctor and prescription.cv_verification_status != "PASSED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot dispense unapproved prescription. Status must be verified as 'APPROVED'.",
        )

    # 3. Check anti-tamper one-time dispensation token
    token_stmt = select(PrescriptionToken).where(
        PrescriptionToken.prescription_id == prescription_id
    )
    token = db.execute(token_stmt).scalar_one_or_none()

    if token and token.is_consumed == 1:
        # Prescription already consumed: raise HTTP 409 Conflict
        dispensed_time_str = token.dispensed_at.isoformat() if token.dispensed_at else "Unknown"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "PRESCRIPTION_ALREADY_DISPENSED",
                "message": "Fraud prevention alert: This prescription has already been dispensed and cannot be reused.",
                "prescription_id": prescription_id,
                "token_hash": token.token_hash,
                "dispensed_at": dispensed_time_str,
                "dispensed_pharmacy_id": token.dispensed_pharmacy_id,
            },
        )

    # If token doesn't exist yet, generate SHA-256 anti-tamper hash
    now = datetime.now(timezone.utc)
    raw_signature = f"RX-{prescription_id}-{prescription.patient_id}-{now.timestamp()}"
    token_hash = hashlib.sha256(raw_signature.encode("utf-8")).hexdigest()

    if not token:
        token = PrescriptionToken(
            prescription_id=prescription_id,
            token_hash=token_hash,
            is_consumed=1,
            dispensed_at=now,
            dispensed_pharmacy_id=pharmacy.pharmacy_id,
        )
        db.add(token)
    else:
        token.is_consumed = 1
        token.dispensed_at = now
        token.dispensed_pharmacy_id = pharmacy.pharmacy_id

    # 4. Atomically decrement stock if medicines are specified in request
    for item in payload.medicine_dispensed_items:
        med_id = item.get("medicine_id")
        qty = item.get("quantity", 0)
        if med_id and qty > 0:
            inv_stmt = (
                select(PharmacyInventory)
                .where(
                    PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id,
                    PharmacyInventory.medicine_id == med_id,
                )
                .with_for_update()
            )
            inv = db.execute(inv_stmt).scalar_one_or_none()
            if inv:
                if inv.stock_quantity < qty:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Cannot dispense item {med_id}: insufficient stock (available: {inv.stock_quantity}, requested: {qty})",
                    )
                inv.stock_quantity -= qty

    db.commit()
    db.refresh(token)

    return DispenseResponse(
        prescription_id=prescription.prescription_id,
        token_id=token.token_id,
        token_hash=token.token_hash,
        is_consumed=bool(token.is_consumed),
        dispensed_at=token.dispensed_at,
        dispensed_pharmacy_id=token.dispensed_pharmacy_id,
        message="Prescription successfully dispensed. One-time token locked against reuse.",
    )
