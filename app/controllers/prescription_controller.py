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
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import get_current_user, require_role
from app.database import get_db
from app.models.order import Prescription, VerificationLog
from app.models.regional_admin import RegionalAdminScope
from app.models.user import Doctor, Hospital, User
from app.services.ocr_service import (
    InvalidPrescriptionFile,
    OCRProcessingError,
    OCRUnavailableError,
    extract_prescription_text,
)
from app.schemas.prescription_schema import (
    AvailableDoctorResponse,
    PrescriptionPaginationResponse,
    PrescriptionDoctorAssignmentRequest,
    PrescriptionResponse,
    PrescriptionVerificationUpdateRequest,
)

router = APIRouter(prefix="/prescriptions", tags=["Prescriptions"])

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads" / "prescriptions"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD_SIZE = 10 * 1024 * 1024


@router.post(
    "",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a prescription for local OCR (PATIENT only)",
)
def upload_prescription(
    file: UploadFile = File(
        ...,
        description="Prescription image or PDF (JPG, PNG, WEBP, PDF; maximum 10 MB)",
    ),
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

    contents = file.file.read(MAX_UPLOAD_SIZE + 1)
    if not contents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded prescription file is empty.",
        )
    if len(contents) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Prescription files must be 10 MB or smaller.",
        )

    try:
        ocr_result = extract_prescription_text(contents, file_ext)
    except InvalidPrescriptionFile as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except OCRUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local prescription OCR is unavailable. Install the project requirements and restart the backend.",
        ) from exc
    except OCRProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    unique_filename = f"rx_{current_user.user_id}_{uuid.uuid4().hex[:12]}{file_ext}"
    saved_path = UPLOAD_DIR / unique_filename

    try:
        saved_path.write_bytes(contents)
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store prescription file.",
        ) from exc

    image_url = f"/static/prescriptions/{unique_filename}"

    new_prescription = Prescription(
        patient_id=current_user.user_id,
        image_url=image_url,
        cv_extracted_text=ocr_result.text or None,
        cv_confidence_score=ocr_result.confidence,
        cv_verification_status="PENDING" if ocr_result.text else "UNREADABLE",
        detected_doctor_reg=None,
        detected_hospital_name=None,
    )
    db.add(new_prescription)
    try:
        db.commit()
    except Exception:
        db.rollback()
        saved_path.unlink(missing_ok=True)
        raise
    db.refresh(new_prescription)

    return PrescriptionResponse.model_validate(new_prescription)


@router.get(
    "/available-doctors",
    response_model=list[AvailableDoctorResponse],
    status_code=status.HTTP_200_OK,
    summary="Search active, verified doctors for prescription review",
)
def get_available_doctors(
    search: str | None = Query(default=None, max_length=150),
    limit: int = Query(default=100, ge=1, le=100),
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> list[AvailableDoctorResponse]:
    statement = (
        select(Doctor)
        .join(User, User.user_id == Doctor.user_id)
        .join(Hospital, Hospital.hospital_id == Doctor.hospital_id)
        .options(selectinload(Doctor.user), selectinload(Doctor.hospital))
        .where(User.is_active == 1, User.is_verified == 1)
    )
    search_term = search.strip() if search else ""
    if search_term:
        pattern = f"%{search_term.lower()}%"
        statement = statement.where(
            or_(
                func.lower(User.name).like(pattern),
                func.lower(Doctor.specialization).like(pattern),
                func.lower(Hospital.hospital_name).like(pattern),
            )
        )

    doctors = db.execute(statement.order_by(User.name, Doctor.doctor_id).limit(limit)).unique().scalars().all()
    return [
        AvailableDoctorResponse(
            doctor_id=doctor.doctor_id,
            name=doctor.user.name,
            specialization=doctor.specialization,
            hospital_name=doctor.hospital.hospital_name,
            hospital_city=doctor.hospital.city,
            hospital_state=doctor.hospital.state,
        )
        for doctor in doctors
    ]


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
    reviewed_by_me: bool = Query(default=False, description="For doctors, include prescriptions reviewed by the current doctor"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PrescriptionPaginationResponse:
    base_stmt = select(Prescription).options(
        selectinload(Prescription.verification_logs),
        selectinload(Prescription.assigned_doctor_profile).selectinload(Doctor.user),
    )
    count_stmt = select(func.count(Prescription.prescription_id))

    # Role-based query filtering
    if current_user.role == "PATIENT":
        # Patient can only inspect their own prescriptions
        base_stmt = base_stmt.where(Prescription.patient_id == current_user.user_id)
        count_stmt = count_stmt.where(Prescription.patient_id == current_user.user_id)

    elif current_user.role == "DOCTOR":
        doctor_id = db.execute(
            select(Doctor.doctor_id).where(Doctor.user_id == current_user.user_id)
        ).scalar_one_or_none()
        if doctor_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Doctor profile not found for authenticated user",
            )

        if reviewed_by_me:
            doctor_prescriptions = select(VerificationLog.prescription_id).where(
                VerificationLog.doctor_id == doctor_id
            )
            visibility_filter = Prescription.prescription_id.in_(doctor_prescriptions)
        else:
            visibility_filter = or_(
                Prescription.assigned_doctor_id == doctor_id,
                Prescription.assigned_doctor_id.is_(None),
            )
        base_stmt = base_stmt.where(visibility_filter)
        count_stmt = count_stmt.where(visibility_filter)

    elif current_user.role == "ADMIN":
        if db.get(RegionalAdminScope, current_user.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Regional administrators cannot access prescriptions.",
            )
        # Global admins can view prescriptions submitted to orders/platform.
        pass

    elif current_user.role == "PHARMACY":
        # Pharmacists can view prescriptions submitted to orders/platform.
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
    "/{prescription_id}/doctor",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Assign a pending prescription to an available doctor (PATIENT only)",
)
def assign_prescription_doctor(
    prescription_id: int,
    assignment: PrescriptionDoctorAssignmentRequest,
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> PrescriptionResponse:
    prescription = db.execute(
        select(Prescription).where(Prescription.prescription_id == prescription_id)
    ).scalar_one_or_none()
    if prescription is None or prescription.patient_id != current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prescription not found",
        )
    if prescription.cv_verification_status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only readable prescriptions awaiting review can be assigned to a doctor.",
        )

    doctor = db.execute(
        select(Doctor)
        .join(User, User.user_id == Doctor.user_id)
        .where(
            Doctor.doctor_id == assignment.doctor_id,
            User.is_active == 1,
            User.is_verified == 1,
        )
    ).scalar_one_or_none()
    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The selected doctor is not available for prescription review.",
        )

    prescription.assigned_doctor_id = doctor.doctor_id
    db.commit()
    updated = db.execute(
        select(Prescription)
        .options(
            selectinload(Prescription.verification_logs),
            selectinload(Prescription.assigned_doctor_profile).selectinload(Doctor.user),
        )
        .where(Prescription.prescription_id == prescription_id)
    ).scalar_one()
    return PrescriptionResponse.model_validate(updated)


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
    if (
        prescription.assigned_doctor_id is not None
        and prescription.assigned_doctor_id != doctor.doctor_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This prescription is assigned to another doctor.",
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
    updated_stmt = (
        select(Prescription)
        .options(selectinload(Prescription.verification_logs))
        .where(Prescription.prescription_id == prescription.prescription_id)
    )
    prescription = db.execute(updated_stmt).scalar_one()

    return PrescriptionResponse.model_validate(prescription)
