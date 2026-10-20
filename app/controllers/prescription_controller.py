import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import get_current_user, require_role
from app.database import get_db
from app.models.order import Prescription, VerificationLog
from app.models.user import Doctor, User
from app.schemas.prescription_schema import (
    PrescriptionPaginationResponse,
    PrescriptionResponse,
    PrescriptionVerificationUpdateRequest,
)

router = APIRouter(prefix="/prescriptions", tags=["Prescriptions"])

UPLOAD_DIR = Path("uploads/prescriptions")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post(
    "",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a new prescription image (PATIENT only)",
)
def upload_prescription(
    file: UploadFile = File(..., description="Prescription image file (PNG, JPG, PDF)"),
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> PrescriptionResponse:
    # 1. Validate file extension
    file_ext = Path(file.filename or "").suffix.lower()
    allowed_extensions = {".jpg", ".jpeg", ".png", ".pdf", ".webp"}
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{file_ext}'. Allowed formats: {list(allowed_extensions)}",
        )

    # 2. Persist mock file reference locally
    unique_filename = f"rx_{current_user.user_id}_{uuid.uuid4().hex[:12]}{file_ext}"
    saved_path = UPLOAD_DIR / unique_filename

    try:
        with open(saved_path, "wb") as buffer:
            contents = file.file.read()
            buffer.write(contents)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to store prescription file: {str(exc)}",
        )

    mock_image_url = f"/static/prescriptions/{unique_filename}"

    # 3. Create record in PRESCRIPTIONS table with cv_verification_status='PENDING'
    new_prescription = Prescription(
        patient_id=current_user.user_id,
        image_url=mock_image_url,
        cv_extracted_text=None,
        cv_confidence_score=None,
        cv_verification_status="PENDING",
        detected_doctor_reg=None,
        detected_hospital_name=None,
    )
    db.add(new_prescription)
    db.commit()
    db.refresh(new_prescription)

    return PrescriptionResponse.model_validate(new_prescription)


@router.get(
    "",
    response_model=PrescriptionPaginationResponse,
    status_code=status.HTTP_200_OK,
    summary="List prescriptions filtered by role permissions and status",
)
def get_prescriptions(
    cv_status: str | None = Query(
        default=None,
        description="Filter by CV verification status (PENDING, PASSED, FLAGGED_SUSPICIOUS, UNREADABLE)",
    ),
    page: int = Query(default=1, ge=1, description="Page number"),
    limit: int = Query(default=20, ge=1, le=100, description="Items per page"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PrescriptionPaginationResponse:
    base_stmt = select(Prescription).options(selectinload(Prescription.verification_logs))
    count_stmt = select(func.count(Prescription.prescription_id))

    # Role-based query filtering
    if current_user.role == "PATIENT":
        # Patient can only inspect their own prescriptions
        base_stmt = base_stmt.where(Prescription.patient_id == current_user.user_id)
        count_stmt = count_stmt.where(Prescription.patient_id == current_user.user_id)

    elif current_user.role == "DOCTOR":
        # Doctor views pending prescriptions assigned to or detected for their hospital
        doctor_stmt = select(Doctor).where(Doctor.user_id == current_user.user_id)
        doctor = db.execute(doctor_stmt).scalar_one_or_none()
        if not doctor:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Doctor profile not found for authenticated user",
            )

        # Show pending verification prescriptions or hospital associated prescriptions
        base_stmt = base_stmt.where(Prescription.cv_verification_status.in_(["PENDING", "FLAGGED_SUSPICIOUS"]))
        count_stmt = count_stmt.where(Prescription.cv_verification_status.in_(["PENDING", "FLAGGED_SUSPICIOUS"]))

    elif current_user.role in ("ADMIN", "PHARMACY"):
        # Pharmacists and Admins can view prescriptions submitted to orders/platform
        pass

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for this role",
        )

    # Optional CV verification status filter
    if cv_status:
        base_stmt = base_stmt.where(Prescription.cv_verification_status == cv_status.upper())
        count_stmt = count_stmt.where(Prescription.cv_verification_status == cv_status.upper())

    total_prescriptions = db.execute(count_stmt).scalar_one()

    offset = (page - 1) * limit
    paginated_stmt = (
        base_stmt.order_by(Prescription.uploaded_at.desc())
        .offset(offset)
        .limit(limit)
    )
    prescriptions = db.execute(paginated_stmt).scalars().all()

    return PrescriptionPaginationResponse(
        total_prescriptions=total_prescriptions,
        page=page,
        limit=limit,
        results=[PrescriptionResponse.model_validate(p) for p in prescriptions],
    )


@router.patch(
    "/{prescription_id}/verifications",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify or reject a prescription and create an audit log (DOCTOR only)",
)
def verify_prescription(
    prescription_id: int,
    verification_in: PrescriptionVerificationUpdateRequest,
    current_user: User = Depends(require_role(["DOCTOR"])),
    db: Session = Depends(get_db),
) -> PrescriptionResponse:
    # 1. Fetch Doctor profile with hospital association
    doc_stmt = select(Doctor).where(Doctor.user_id == current_user.user_id)
    doctor = db.execute(doc_stmt).scalar_one_or_none()
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor profile not found for authenticated user",
        )

    # 2. Fetch Prescription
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

    # 3. Update Prescription status
    prescription.cv_verification_status = (
        "PASSED" if verification_in.status == "APPROVED" else "FLAGGED_SUSPICIOUS"
    )

    # 4. Create audit row in VERIFICATION_LOGS
    audit_log = VerificationLog(
        prescription_id=prescription.prescription_id,
        doctor_id=doctor.doctor_id,
        hospital_id=doctor.hospital_id,
        status=verification_in.status,
        remarks=verification_in.remarks.strip(),
        verified_at=datetime.now(timezone.utc),
    )
    db.add(audit_log)
    db.commit()
    db.refresh(prescription)

    return PrescriptionResponse.model_validate(prescription)
