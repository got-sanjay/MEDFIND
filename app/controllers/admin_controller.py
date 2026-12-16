"""Read-only endpoints for the administrator dashboard."""

from datetime import datetime

import math

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import extract, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm import selectinload

from app.core.security import get_password_hash, require_role
from app.database import get_db
from app.models.medicine import Pharmacy, PharmacyInventory
from app.models.order import Order, OrderItem, Prescription, VerificationLog
from app.models.regional_admin import RegionalAdminScope
from app.models.user import Doctor, Hospital, User
from app.schemas.admin_schema import (
    AccountStatusRequest,
    ActivityItem,
    AdminAnalyticsResponse,
    AdminDoctorListResponse,
    AdminDoctorResponse,
    AdminDoctorUpdateRequest,
    AdminIdentity,
    AdminInventoryItem,
    AdminOrderListResponse,
    AdminOrderResponse,
    AdminOrderItem,
    AdminOverviewResponse,
    AdminPharmacyListResponse,
    AdminPharmacyResponse,
    AdminPharmacyUpdateRequest,
    AdminPrescriptionListResponse,
    AdminPrescriptionResponse,
    AdminTotals,
    AdminUserListResponse,
    AdminUserResponse,
    AdminUserUpdateRequest,
    MonthlyCount,
    PaginatedMeta,
    PendingAccount,
    PendingCounts,
    PendingPrescription,
    RegionalAdminCreateRequest,
    RegionalAdminCreateResponse,
    VerificationRequest,
)

router = APIRouter(prefix="/admin", tags=["Admin"])

CHART_MONTHS = 6
RECENT_LIMIT = 8
PENDING_LIMIT = 5


def _last_months(now: datetime, count: int) -> list[tuple[int, int]]:
    """Returns (year, month) pairs ending with the current month, oldest first."""
    current = now.year * 12 + now.month - 1
    return [(index // 12, index % 12 + 1) for index in range(current - count + 1, current + 1)]


def _monthly_counts(db: Session, id_column, date_column, count: int = CHART_MONTHS) -> list[MonthlyCount]:
    months = _last_months(datetime.now(), count)
    start = datetime(months[0][0], months[0][1], 1)
    year = extract("year", date_column)
    month = extract("month", date_column)
    rows = db.execute(
        select(year, month, func.count(id_column)).where(date_column >= start).group_by(year, month)
    ).all()
    counts = {(int(y), int(m)): total for y, m, total in rows}
    return [MonthlyCount(month=f"{y:04d}-{m:02d}", count=counts.get((y, m), 0)) for y, m in months]


def _joined_monthly_counts(db: Session, id_column, date_column, join_model, join_condition, count: int = CHART_MONTHS) -> list[MonthlyCount]:
    months = _last_months(datetime.now(), count)
    start = datetime(months[0][0], months[0][1], 1)
    year = extract("year", date_column)
    month = extract("month", date_column)
    rows = db.execute(
        select(year, month, func.count(id_column))
        .join(join_model, join_condition)
        .where(date_column >= start)
        .group_by(year, month)
    ).all()
    counts = {(int(y), int(m)): total for y, m, total in rows}
    return [MonthlyCount(month=f"{y:04d}-{m:02d}", count=counts.get((y, m), 0)) for y, m in months]


def _count(db: Session, column, *conditions) -> int:
    return db.execute(select(func.count(column)).where(*conditions)).scalar_one()


def _regional_scope(db: Session, current_user: User) -> RegionalAdminScope | None:
    return db.get(RegionalAdminScope, current_user.user_id)


def require_global_admin(
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> User:
    if _regional_scope(db, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This administrator is limited to pharmacy and doctor management in their assigned region.",
        )
    return current_user


def _pharmacy_region_filter(scope: RegionalAdminScope):
    return (
        func.lower(Pharmacy.city) == scope.city.casefold(),
        func.lower(Pharmacy.state) == scope.state.casefold(),
    )


def _hospital_region_filter(scope: RegionalAdminScope):
    return (
        func.lower(Hospital.city) == scope.city.casefold(),
        func.lower(Hospital.state) == scope.state.casefold(),
    )


def _require_pharmacy_region(
    db: Session,
    current_user: User,
    pharmacy: Pharmacy | None,
) -> Pharmacy:
    scope = _regional_scope(db, current_user)
    if not pharmacy:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pharmacy not found")
    if scope and (
        not pharmacy.city
        or not pharmacy.state
        or pharmacy.city.casefold() != scope.city.casefold()
        or pharmacy.state.casefold() != scope.state.casefold()
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pharmacy not found")
    return pharmacy


def _require_doctor_region(
    db: Session,
    current_user: User,
    doctor: Doctor | None,
) -> Doctor:
    scope = _regional_scope(db, current_user)
    if not doctor or not doctor.hospital:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found")
    hospital = doctor.hospital
    if scope and (
        not hospital.city
        or not hospital.state
        or hospital.city.casefold() != scope.city.casefold()
        or hospital.state.casefold() != scope.state.casefold()
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found")
    return doctor


def _recent_activity(db: Session) -> list[ActivityItem]:
    items: list[ActivityItem] = []

    for user_id, name, role, created_at in db.execute(
        select(User.user_id, User.name, User.role, User.created_at)
        .order_by(User.created_at.desc())
        .limit(RECENT_LIMIT)
    ):
        items.append(ActivityItem(
            id=f"user-{user_id}", type="USER_REGISTERED", title=f"{name} registered",
            detail=f"{role.capitalize()} account", occurred_at=created_at,
        ))

    for prescription_id, uploaded_at in db.execute(
        select(Prescription.prescription_id, Prescription.uploaded_at)
        .order_by(Prescription.uploaded_at.desc())
        .limit(RECENT_LIMIT)
    ):
        items.append(ActivityItem(
            id=f"prescription-{prescription_id}", type="PRESCRIPTION_UPLOADED",
            title=f"Prescription #{prescription_id} uploaded", detail="Submitted by a patient",
            occurred_at=uploaded_at,
        ))

    for verification_id, prescription_id, status, verified_at in db.execute(
        select(
            VerificationLog.verification_id, VerificationLog.prescription_id,
            VerificationLog.status, VerificationLog.verified_at,
        )
        .where(VerificationLog.verified_at.is_not(None))
        .order_by(VerificationLog.verified_at.desc())
        .limit(RECENT_LIMIT)
    ):
        items.append(ActivityItem(
            id=f"review-{verification_id}", type="PRESCRIPTION_REVIEWED",
            title=f"Prescription #{prescription_id} reviewed",
            detail=status.replace("_", " ").capitalize(), occurred_at=verified_at,
        ))

    for order_id, total_amount, created_at in db.execute(
        select(Order.order_id, Order.total_amount, Order.created_at)
        .order_by(Order.created_at.desc())
        .limit(RECENT_LIMIT)
    ):
        items.append(ActivityItem(
            id=f"order-{order_id}", type="ORDER_PLACED", title=f"Order #{order_id} placed",
            detail=f"Total ₹{total_amount:,.2f}", occurred_at=created_at,
        ))

    # Drop timezone info so values from different columns stay comparable.
    items.sort(key=lambda item: item.occurred_at.replace(tzinfo=None), reverse=True)
    return items[:RECENT_LIMIT]


@router.get("/overview", response_model=AdminOverviewResponse, summary="Dashboard summary (ADMIN only)")
def get_overview(
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminOverviewResponse:
    scope = _regional_scope(db, current_user)
    if scope:
        pharmacy_conditions = _pharmacy_region_filter(scope)
        hospital_conditions = _hospital_region_filter(scope)
        regional_user_ids = select(Pharmacy.user_id).where(*pharmacy_conditions).union(
            select(Doctor.user_id).join(Hospital, Hospital.hospital_id == Doctor.hospital_id).where(*hospital_conditions)
        )
        pending_accounts = db.execute(
            select(User.user_id, User.name, User.role, User.created_at)
            .where(User.is_verified == 0, User.user_id.in_(regional_user_ids))
            .order_by(User.created_at)
            .limit(PENDING_LIMIT)
        ).all()
        pending_doctors = db.execute(
            select(func.count(Doctor.doctor_id))
            .join(User, User.user_id == Doctor.user_id)
            .join(Hospital, Hospital.hospital_id == Doctor.hospital_id)
            .where(User.is_verified == 0, *hospital_conditions)
        ).scalar_one()
        pending_pharmacies = db.execute(
            select(func.count(Pharmacy.pharmacy_id))
            .join(User, User.user_id == Pharmacy.user_id)
            .where(User.is_verified == 0, *pharmacy_conditions)
        ).scalar_one()
        return AdminOverviewResponse(
            admin=AdminIdentity(
                name=current_user.name,
                email=current_user.email,
                is_global_admin=False,
                region_city=scope.city,
                region_state=scope.state,
            ),
            totals=AdminTotals(
                users=None,
                pharmacies=_count(db, Pharmacy.pharmacy_id, *pharmacy_conditions),
                doctors=db.execute(
                    select(func.count(Doctor.doctor_id))
                    .join(Hospital, Hospital.hospital_id == Doctor.hospital_id)
                    .where(*hospital_conditions)
                ).scalar_one(),
                prescriptions=None,
                orders=None,
            ),
            active_accounts=_count(
                db,
                User.user_id,
                User.user_id.in_(regional_user_ids),
                User.is_active == 1,
            ),
            inactive_accounts=_count(
                db,
                User.user_id,
                User.user_id.in_(regional_user_ids),
                User.is_active == 0,
            ),
            registrations_by_month=[],
            pharmacy_registrations_by_month=[],
            doctor_registrations_by_month=[],
            prescriptions_by_month=[],
            orders_by_month=[],
            recent_activity=[],
            pending=PendingCounts(
                doctor_accounts=pending_doctors,
                pharmacy_accounts=pending_pharmacies,
                prescriptions=None,
            ),
            pending_accounts=[PendingAccount(**row._mapping) for row in pending_accounts],
            pending_prescriptions=[],
        )

    unverified = User.is_verified == 0
    awaiting_review = Prescription.cv_verification_status == "PENDING"

    pending_accounts = db.execute(
        select(User.user_id, User.name, User.role, User.created_at)
        .where(unverified, User.role.in_(["DOCTOR", "PHARMACY"]))
        .order_by(User.created_at)
        .limit(PENDING_LIMIT)
    ).all()
    pending_prescriptions = db.execute(
        select(Prescription.prescription_id, Prescription.uploaded_at)
        .where(awaiting_review)
        .order_by(Prescription.uploaded_at)
        .limit(PENDING_LIMIT)
    ).all()

    return AdminOverviewResponse(
        admin=AdminIdentity(name=current_user.name, email=current_user.email),
        totals=AdminTotals(
            users=_count(db, User.user_id),
            pharmacies=_count(db, Pharmacy.pharmacy_id),
            doctors=_count(db, Doctor.doctor_id),
            prescriptions=_count(db, Prescription.prescription_id),
            orders=_count(db, Order.order_id),
        ),
        active_accounts=_count(db, User.user_id, User.is_active == 1),
        inactive_accounts=_count(db, User.user_id, User.is_active == 0),
        registrations_by_month=_monthly_counts(db, User.user_id, User.created_at),
        pharmacy_registrations_by_month=_joined_monthly_counts(
            db, Pharmacy.pharmacy_id, User.created_at, User, User.user_id == Pharmacy.user_id
        ),
        doctor_registrations_by_month=_joined_monthly_counts(
            db, Doctor.doctor_id, User.created_at, User, User.user_id == Doctor.user_id
        ),
        prescriptions_by_month=_monthly_counts(db, Prescription.prescription_id, Prescription.uploaded_at),
        orders_by_month=_monthly_counts(db, Order.order_id, Order.created_at),
        recent_activity=_recent_activity(db),
        pending=PendingCounts(
            doctor_accounts=_count(db, User.user_id, unverified, User.role == "DOCTOR"),
            pharmacy_accounts=_count(db, User.user_id, unverified, User.role == "PHARMACY"),
            prescriptions=_count(db, Prescription.prescription_id, awaiting_review),
        ),
        pending_accounts=[PendingAccount(**row._mapping) for row in pending_accounts],
        pending_prescriptions=[PendingPrescription(**row._mapping) for row in pending_prescriptions],
    )


@router.post(
    "/regional-admins",
    response_model=RegionalAdminCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_regional_admin(
    payload: RegionalAdminCreateRequest,
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> RegionalAdminCreateResponse:
    email = str(payload.email).strip().lower()
    phone_number = payload.phone_number.strip()
    city = payload.city.strip()
    state_name = payload.state.strip()
    password = payload.password.get_secret_value()
    confirmation = payload.confirm_password.get_secret_value()
    if len(city) < 2 or len(state_name) < 2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "City and state must each contain at least two characters")
    if not 8 <= len(password) <= 64:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Password must be between 8 and 64 characters.")
    if password != confirmation:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Password and confirmation do not match.")
    duplicate = db.execute(
        select(User.user_id).where(
            or_(
                func.lower(User.email) == email,
                func.lower(User.phone_number) == phone_number.lower(),
            )
        )
    ).scalar_one_or_none()
    if duplicate:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email or phone number is already in use")

    user = User(
        name=payload.name.strip(),
        email=email,
        phone_number=phone_number,
        password_hash=get_password_hash(password),
        role="ADMIN",
        is_verified=1,
        is_active=1,
    )
    db.add(user)
    try:
        db.flush()
        db.add(
            RegionalAdminScope(
                user_id=user.user_id,
                city=city,
                state=state_name,
                created_by_user_id=current_user.user_id,
            )
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        message = str(exc.orig).lower()
        if "unique" in message or "ora-00001" in message:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Email or phone number is already in use",
            ) from exc
        raise

    return RegionalAdminCreateResponse(
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        city=city,
        state=state_name,
    )


@router.get("/users", response_model=AdminUserListResponse)
def list_users(
    search: str | None = Query(default=None),
    role: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sort: str = Query(default="created_at"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminUserListResponse:
    stmt = select(User)
    count_stmt = select(func.count(User.user_id))
    if search:
        pattern = f"%{search.strip().lower()}%"
        condition = or_(
            func.lower(User.name).like(pattern),
            func.lower(User.email).like(pattern),
        )
        if search.strip().isdigit():
            condition = or_(condition, User.user_id == int(search.strip()))
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)
    if role:
        stmt = stmt.where(User.role == role.upper())
        count_stmt = count_stmt.where(User.role == role.upper())
    if status:
        if status.lower() == "active":
            stmt = stmt.where(User.is_active == 1)
            count_stmt = count_stmt.where(User.is_active == 1)
        elif status.lower() == "inactive":
            stmt = stmt.where(User.is_active == 0)
            count_stmt = count_stmt.where(User.is_active == 0)

    sort_columns = {
        "name": User.name,
        "email": User.email,
        "role": User.role,
        "created_at": User.created_at,
    }
    sort_column = sort_columns.get(sort, User.created_at)
    stmt = stmt.order_by(sort_column.desc() if sort == "-created_at" else sort_column)
    total = db.execute(count_stmt).scalar_one()
    users = db.execute(stmt.offset((page - 1) * limit).limit(limit)).scalars().all()
    return AdminUserListResponse(
        meta=PaginatedMeta(total=total, page=page, limit=limit, pages=max(1, math.ceil(total / limit))),
        results=[AdminUserResponse.model_validate(user) for user in users],
    )


@router.get("/users/{user_id}", response_model=AdminUserResponse)
def get_user(
    user_id: int,
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    user = db.execute(select(User).where(User.user_id == user_id)).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return AdminUserResponse.model_validate(user)


@router.patch("/users/{user_id}", response_model=AdminUserResponse)
def update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    user = db.execute(select(User).where(User.user_id == user_id)).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    duplicate = db.execute(select(User.user_id).where(
        or_(func.lower(User.email) == payload.email.lower().strip(),
            func.lower(User.phone_number) == payload.phone_number.strip().lower())
    ).where(User.user_id != user_id)).scalar_one_or_none()
    if duplicate:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email or phone number is already in use")
    for field, value in payload.model_dump().items():
        setattr(user, field, value.strip() if isinstance(value, str) else value)
    user.email = payload.email.lower().strip()
    if user.role != "ADMIN":
        scope = db.get(RegionalAdminScope, user.user_id)
        if scope:
            db.delete(scope)
    db.commit()
    db.refresh(user)
    return AdminUserResponse.model_validate(user)


@router.patch("/users/{user_id}/status", response_model=AdminUserResponse)
def set_user_status(
    user_id: int,
    payload: AccountStatusRequest,
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    if user_id == current_user.user_id and not payload.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot deactivate your own administrator account")
    user = db.execute(select(User).where(User.user_id == user_id)).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    user.is_active = 1 if payload.is_active else 0
    db.commit()
    db.refresh(user)
    return AdminUserResponse.model_validate(user)


@router.get("/users/{user_id}/prescriptions", response_model=AdminPrescriptionListResponse)
def get_user_prescriptions(
    user_id: int,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminPrescriptionListResponse:
    stmt = select(Prescription).where(Prescription.patient_id == user_id)
    count = db.execute(select(func.count(Prescription.prescription_id)).where(Prescription.patient_id == user_id)).scalar_one()
    rows = db.execute(stmt.order_by(Prescription.uploaded_at.desc()).offset((page - 1) * limit).limit(limit)).scalars().all()
    patient = db.execute(select(User).where(User.user_id == user_id)).scalar_one_or_none()
    if not patient:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    results = [_admin_prescription(db, row) for row in rows]
    return AdminPrescriptionListResponse(meta=PaginatedMeta(total=count, page=page, limit=limit, pages=max(1, math.ceil(count / limit))), results=results)


@router.get("/users/{user_id}/orders", response_model=AdminOrderListResponse)
def get_user_orders(
    user_id: int,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminOrderListResponse:
    stmt = select(Order).options(selectinload(Order.items).selectinload(OrderItem.medicine), selectinload(Order.patient), selectinload(Order.pharmacy)).where(Order.patient_id == user_id)
    count = db.execute(select(func.count(Order.order_id)).where(Order.patient_id == user_id)).scalar_one()
    rows = db.execute(stmt.order_by(Order.created_at.desc()).offset((page - 1) * limit).limit(limit)).scalars().all()
    results = [_admin_order(row) for row in rows]
    return AdminOrderListResponse(meta=PaginatedMeta(total=count, page=page, limit=limit, pages=max(1, math.ceil(count / limit))), results=results)


def _admin_prescription(db: Session, prescription: Prescription) -> AdminPrescriptionResponse:
    patient = db.execute(select(User).where(User.user_id == prescription.patient_id)).scalar_one_or_none()
    latest = db.execute(
        select(VerificationLog).where(VerificationLog.prescription_id == prescription.prescription_id)
        .order_by(VerificationLog.verified_at.desc().nullslast())
        .limit(1)
    ).scalar_one_or_none()
    doctor_name = prescription.assigned_doctor_name
    if doctor_name is None and latest and latest.doctor_id:
        doctor_name = db.execute(
            select(User.name).join(Doctor, Doctor.user_id == User.user_id)
            .where(Doctor.doctor_id == latest.doctor_id)
        ).scalar_one_or_none()
    return AdminPrescriptionResponse(
        prescription_id=prescription.prescription_id,
        patient_id=prescription.patient_id,
        patient_name=patient.name if patient else "Unknown",
        patient_email=patient.email if patient else "",
        image_url=prescription.image_url,
        cv_verification_status=prescription.cv_verification_status,
        cv_confidence_score=prescription.cv_confidence_score,
        cv_extracted_text=prescription.cv_extracted_text,
        uploaded_at=prescription.uploaded_at,
        assigned_doctor=doctor_name,
        review_status=latest.status if latest else None,
        review_remarks=latest.remarks if latest else None,
        reviewed_at=latest.verified_at if latest else None,
    )


def _admin_order(order: Order) -> AdminOrderResponse:
    return AdminOrderResponse(
        order_id=order.order_id,
        patient_id=order.patient_id,
        patient_name=order.patient.name if order.patient else "Unknown",
        pharmacy_id=order.pharmacy_id,
        pharmacy_name=order.pharmacy.pharmacy_name if order.pharmacy else "Unknown",
        prescription_id=order.prescription_id,
        fulfillment_type=order.fulfillment_type,
        total_amount=order.total_amount,
        order_status=order.order_status,
        created_at=order.created_at,
        items=[
            AdminOrderItem(
                medicine_id=item.medicine_id,
                medicine_name=item.medicine.brand_name if item.medicine else "Unknown",
                quantity=item.quantity,
                price_at_booking=item.price_at_booking,
            )
            for item in order.items
        ],
    )


@router.get("/pharmacies", response_model=AdminPharmacyListResponse)
def list_pharmacies(
    search: str | None = Query(default=None),
    verification: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminPharmacyListResponse:
    scope = _regional_scope(db, current_user)
    stmt = (
        select(Pharmacy)
        .join(User, User.user_id == Pharmacy.user_id)
        .options(selectinload(Pharmacy.user))
    )
    count_stmt = select(func.count(Pharmacy.pharmacy_id)).join(
        User, User.user_id == Pharmacy.user_id
    )
    if scope:
        region_filter = _pharmacy_region_filter(scope)
        stmt = stmt.where(*region_filter)
        count_stmt = count_stmt.where(*region_filter)
    if search:
        pattern = f"%{search.strip().lower()}%"
        condition = or_(
            func.lower(Pharmacy.pharmacy_name).like(pattern),
            func.lower(Pharmacy.address).like(pattern),
            func.lower(Pharmacy.license_number).like(pattern),
            func.lower(User.name).like(pattern),
            func.lower(User.email).like(pattern),
            func.lower(User.phone_number).like(pattern),
        )
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)
    if status:
        is_active = 1 if status.lower() == "active" else 0
        stmt = stmt.where(Pharmacy.is_active == is_active)
        count_stmt = count_stmt.where(Pharmacy.is_active == is_active)
    if verification:
        verified = 1 if verification.lower() == "verified" else 0
        stmt = stmt.where(User.is_verified == verified)
        count_stmt = count_stmt.where(User.is_verified == verified)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.order_by(Pharmacy.pharmacy_id.desc()).offset((page - 1) * limit).limit(limit)).scalars().all()
    results = []
    for pharmacy in rows:
        owner = pharmacy.user
        inventory_count = None
        order_count = None
        if not scope:
            inventory_count = db.execute(select(func.count(PharmacyInventory.inventory_id)).where(PharmacyInventory.pharmacy_id == pharmacy.pharmacy_id)).scalar_one()
            order_count = db.execute(select(func.count(Order.order_id)).where(Order.pharmacy_id == pharmacy.pharmacy_id)).scalar_one()
        results.append(AdminPharmacyResponse(
            pharmacy_id=pharmacy.pharmacy_id, user_id=pharmacy.user_id,
            pharmacy_name=pharmacy.pharmacy_name, owner_name=owner.name if owner else "Unknown",
            email=owner.email if owner else "", phone_number=owner.phone_number if owner else "",
            address=pharmacy.address, city=pharmacy.city, state=pharmacy.state,
            license_number=pharmacy.license_number,
            latitude=pharmacy.latitude, longitude=pharmacy.longitude,
            registration_date=owner.created_at if owner else datetime.now(),
            verification_status="VERIFIED" if owner and owner.is_verified else "PENDING",
            is_active=owner.is_active if owner else pharmacy.is_active,
            inventory_count=inventory_count, order_count=order_count,
        ))
    return AdminPharmacyListResponse(meta=PaginatedMeta(total=total, page=page, limit=limit, pages=max(1, math.ceil(total / limit))), results=results)


@router.get("/pharmacies/{pharmacy_id}", response_model=AdminPharmacyResponse)
def get_pharmacy(
    pharmacy_id: int,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminPharmacyResponse:
    pharmacy = db.execute(select(Pharmacy).options(selectinload(Pharmacy.user)).where(Pharmacy.pharmacy_id == pharmacy_id)).scalar_one_or_none()
    pharmacy = _require_pharmacy_region(db, current_user, pharmacy)
    scope = _regional_scope(db, current_user)
    owner = pharmacy.user
    inventory_count = None
    order_count = None
    if not scope:
        inventory_count = db.execute(select(func.count(PharmacyInventory.inventory_id)).where(PharmacyInventory.pharmacy_id == pharmacy_id)).scalar_one()
        order_count = db.execute(select(func.count(Order.order_id)).where(Order.pharmacy_id == pharmacy_id)).scalar_one()
    return AdminPharmacyResponse(
        pharmacy_id=pharmacy.pharmacy_id, user_id=pharmacy.user_id,
        pharmacy_name=pharmacy.pharmacy_name, owner_name=owner.name if owner else "Unknown",
        email=owner.email if owner else "", phone_number=owner.phone_number if owner else "",
        address=pharmacy.address, city=pharmacy.city, state=pharmacy.state,
        license_number=pharmacy.license_number,
        latitude=pharmacy.latitude, longitude=pharmacy.longitude,
        registration_date=owner.created_at if owner else datetime.now(),
        verification_status="VERIFIED" if owner and owner.is_verified else "PENDING",
        is_active=owner.is_active if owner else pharmacy.is_active,
        inventory_count=inventory_count, order_count=order_count,
    )


@router.patch("/pharmacies/{pharmacy_id}", response_model=AdminPharmacyResponse)
def update_pharmacy(
    pharmacy_id: int,
    payload: AdminPharmacyUpdateRequest,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminPharmacyResponse:
    pharmacy = db.execute(select(Pharmacy).options(selectinload(Pharmacy.user)).where(Pharmacy.pharmacy_id == pharmacy_id)).scalar_one_or_none()
    pharmacy = _require_pharmacy_region(db, current_user, pharmacy)
    scope = _regional_scope(db, current_user)
    if scope and (
        payload.city.casefold() != scope.city.casefold()
        or payload.state.casefold() != scope.state.casefold()
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A regional administrator cannot move a pharmacy outside their assigned region")
    pharmacy.pharmacy_name = payload.pharmacy_name.strip()
    pharmacy.license_number = payload.license_number.strip()
    pharmacy.address = payload.address.strip()
    pharmacy.city = payload.city.strip()
    pharmacy.state = payload.state.strip()
    pharmacy.latitude = payload.latitude
    pharmacy.longitude = payload.longitude
    db.commit()
    db.refresh(pharmacy)
    return get_pharmacy(pharmacy_id, current_user, db)


@router.patch("/pharmacies/{pharmacy_id}/verification", response_model=AdminPharmacyResponse)
def verify_pharmacy(
    pharmacy_id: int,
    payload: VerificationRequest,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminPharmacyResponse:
    pharmacy = db.execute(select(Pharmacy).options(selectinload(Pharmacy.user)).where(Pharmacy.pharmacy_id == pharmacy_id)).scalar_one_or_none()
    pharmacy = _require_pharmacy_region(db, current_user, pharmacy)
    if not pharmacy.user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pharmacy not found")
    if not payload.approved and not (payload.remarks or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Remarks are required when rejecting a pharmacy")
    pharmacy.user.is_verified = 1 if payload.approved else 0
    pharmacy.is_active = 1 if payload.approved else 0
    pharmacy.user.is_active = 1 if payload.approved else 0
    db.commit()
    db.refresh(pharmacy)
    return get_pharmacy(pharmacy_id, current_user, db)


@router.patch("/pharmacies/{pharmacy_id}/status", response_model=AdminPharmacyResponse)
def set_pharmacy_status(
    pharmacy_id: int,
    payload: AccountStatusRequest,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminPharmacyResponse:
    pharmacy = db.execute(select(Pharmacy).options(selectinload(Pharmacy.user)).where(Pharmacy.pharmacy_id == pharmacy_id)).scalar_one_or_none()
    pharmacy = _require_pharmacy_region(db, current_user, pharmacy)
    if not pharmacy.user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pharmacy not found")
    pharmacy.is_active = 1 if payload.is_active else 0
    pharmacy.user.is_active = 1 if payload.is_active else 0
    db.commit()
    db.refresh(pharmacy)
    return get_pharmacy(pharmacy_id, current_user, db)


@router.get("/pharmacies/{pharmacy_id}/inventory", response_model=list[AdminInventoryItem])
def get_pharmacy_inventory(
    pharmacy_id: int,
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> list[AdminInventoryItem]:
    rows = db.execute(select(PharmacyInventory).options(selectinload(PharmacyInventory.medicine)).where(PharmacyInventory.pharmacy_id == pharmacy_id).order_by(PharmacyInventory.inventory_id)).scalars().all()
    return [AdminInventoryItem(
        inventory_id=row.inventory_id, medicine_id=row.medicine_id,
        medicine_name=row.medicine.brand_name if row.medicine else "Unknown",
        batch_number=row.batch_number, stock_quantity=row.stock_quantity,
        unit_price=row.unit_price, expiry_date=row.expiry_date,
        reorder_threshold=row.reorder_threshold,
    ) for row in rows]


@router.get("/pharmacies/{pharmacy_id}/orders", response_model=AdminOrderListResponse)
def get_pharmacy_orders(
    pharmacy_id: int,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminOrderListResponse:
    stmt = select(Order).options(selectinload(Order.items).selectinload(OrderItem.medicine), selectinload(Order.patient), selectinload(Order.pharmacy)).where(Order.pharmacy_id == pharmacy_id)
    count = db.execute(select(func.count(Order.order_id)).where(Order.pharmacy_id == pharmacy_id)).scalar_one()
    rows = db.execute(stmt.order_by(Order.created_at.desc()).offset((page - 1) * limit).limit(limit)).scalars().all()
    return AdminOrderListResponse(meta=PaginatedMeta(total=count, page=page, limit=limit, pages=max(1, math.ceil(count / limit))), results=[_admin_order(row) for row in rows])


@router.get("/doctors", response_model=AdminDoctorListResponse)
def list_doctors(
    search: str | None = Query(default=None),
    verification: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminDoctorListResponse:
    scope = _regional_scope(db, current_user)
    stmt = (
        select(Doctor)
        .join(User, User.user_id == Doctor.user_id)
        .join(Hospital, Hospital.hospital_id == Doctor.hospital_id)
        .options(selectinload(Doctor.user), selectinload(Doctor.hospital))
    )
    count_stmt = (
        select(func.count(Doctor.doctor_id))
        .join(User, User.user_id == Doctor.user_id)
        .join(Hospital, Hospital.hospital_id == Doctor.hospital_id)
    )
    if scope:
        region_filter = _hospital_region_filter(scope)
        stmt = stmt.where(*region_filter)
        count_stmt = count_stmt.where(*region_filter)
    if search:
        pattern = f"%{search.strip().lower()}%"
        condition = or_(
            func.lower(Doctor.specialization).like(pattern),
            func.lower(Doctor.license_number).like(pattern),
            func.lower(User.name).like(pattern),
            func.lower(User.email).like(pattern),
            func.lower(User.phone_number).like(pattern),
            func.lower(Hospital.hospital_name).like(pattern),
        )
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)
    if verification:
        verified = 1 if verification.lower() == "verified" else 0
        stmt = stmt.where(User.is_verified == verified)
        count_stmt = count_stmt.where(User.is_verified == verified)
    if status:
        is_active = 1 if status.lower() == "active" else 0
        stmt = stmt.where(User.is_active == is_active)
        count_stmt = count_stmt.where(User.is_active == is_active)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.order_by(Doctor.doctor_id.desc()).offset((page - 1) * limit).limit(limit)).unique().scalars().all()
    results = [
        AdminDoctorResponse(
            doctor_id=row.doctor_id, user_id=row.user_id, name=row.user.name if row.user else "Unknown",
            email=row.user.email if row.user else "", phone_number=row.user.phone_number if row.user else "",
            specialization=row.specialization, license_number=row.license_number,
            hospital_name=row.hospital.hospital_name if row.hospital else "Unknown",
            hospital_address=row.hospital.address if row.hospital else "",
            hospital_city=row.hospital.city if row.hospital else None,
            hospital_state=row.hospital.state if row.hospital else None,
            registration_date=row.user.created_at if row.user else datetime.now(),
            verification_status="VERIFIED" if row.user and row.user.is_verified else "PENDING",
            is_active=row.user.is_active if row.user else 0,
        ) for row in rows
    ]
    return AdminDoctorListResponse(meta=PaginatedMeta(total=total, page=page, limit=limit, pages=max(1, math.ceil(total / limit))), results=results)


@router.get("/doctors/{doctor_id}", response_model=AdminDoctorResponse)
def get_doctor(
    doctor_id: int,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminDoctorResponse:
    row = db.execute(select(Doctor).options(selectinload(Doctor.user), selectinload(Doctor.hospital)).where(Doctor.doctor_id == doctor_id)).scalar_one_or_none()
    row = _require_doctor_region(db, current_user, row)
    return AdminDoctorResponse(
        doctor_id=row.doctor_id, user_id=row.user_id, name=row.user.name if row.user else "Unknown",
        email=row.user.email if row.user else "", phone_number=row.user.phone_number if row.user else "",
        specialization=row.specialization, license_number=row.license_number,
        hospital_name=row.hospital.hospital_name if row.hospital else "Unknown",
        hospital_address=row.hospital.address if row.hospital else "",
        hospital_city=row.hospital.city if row.hospital else None,
        hospital_state=row.hospital.state if row.hospital else None,
        registration_date=row.user.created_at if row.user else datetime.now(),
        verification_status="VERIFIED" if row.user and row.user.is_verified else "PENDING",
        is_active=row.user.is_active if row.user else 0,
    )


@router.patch("/doctors/{doctor_id}", response_model=AdminDoctorResponse)
def update_doctor(
    doctor_id: int,
    payload: AdminDoctorUpdateRequest,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminDoctorResponse:
    row = db.execute(select(Doctor).options(selectinload(Doctor.user), selectinload(Doctor.hospital)).where(Doctor.doctor_id == doctor_id)).scalar_one_or_none()
    row = _require_doctor_region(db, current_user, row)
    scope = _regional_scope(db, current_user)
    if scope and (
        payload.hospital_city.casefold() != scope.city.casefold()
        or payload.hospital_state.casefold() != scope.state.casefold()
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A regional administrator cannot move a hospital outside their assigned region")
    row.specialization = payload.specialization.strip()
    row.license_number = payload.license_number.strip()
    row.user.name = payload.name.strip()
    row.hospital.hospital_name = payload.hospital_name.strip()
    row.hospital.address = payload.hospital_address.strip()
    row.hospital.city = payload.hospital_city.strip()
    row.hospital.state = payload.hospital_state.strip()
    db.commit()
    db.refresh(row)
    return get_doctor(doctor_id, current_user, db)


@router.patch("/doctors/{doctor_id}/verification", response_model=AdminDoctorResponse)
def verify_doctor(
    doctor_id: int,
    payload: VerificationRequest,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminDoctorResponse:
    row = db.execute(select(Doctor).options(selectinload(Doctor.user), selectinload(Doctor.hospital)).where(Doctor.doctor_id == doctor_id)).scalar_one_or_none()
    row = _require_doctor_region(db, current_user, row)
    if not row.user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found")
    if not payload.approved and not (payload.remarks or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Remarks are required when rejecting a doctor")
    row.user.is_verified = 1 if payload.approved else 0
    db.commit()
    db.refresh(row)
    return get_doctor(doctor_id, current_user, db)


@router.patch("/doctors/{doctor_id}/status", response_model=AdminDoctorResponse)
def set_doctor_status(
    doctor_id: int,
    payload: AccountStatusRequest,
    current_user: User = Depends(require_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> AdminDoctorResponse:
    row = db.execute(select(Doctor).options(selectinload(Doctor.user), selectinload(Doctor.hospital)).where(Doctor.doctor_id == doctor_id)).scalar_one_or_none()
    row = _require_doctor_region(db, current_user, row)
    if not row.user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doctor not found")
    row.user.is_active = 1 if payload.is_active else 0
    db.commit()
    db.refresh(row)
    return get_doctor(doctor_id, current_user, db)


@router.get("/doctors/{doctor_id}/prescriptions", response_model=AdminPrescriptionListResponse)
def get_doctor_prescriptions(
    doctor_id: int,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminPrescriptionListResponse:
    presc_ids = select(VerificationLog.prescription_id).where(VerificationLog.doctor_id == doctor_id)
    stmt = select(Prescription).where(Prescription.prescription_id.in_(presc_ids))
    count = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.order_by(Prescription.uploaded_at.desc()).offset((page - 1) * limit).limit(limit)).scalars().all()
    return AdminPrescriptionListResponse(meta=PaginatedMeta(total=count, page=page, limit=limit, pages=max(1, math.ceil(count / limit))), results=[_admin_prescription(db, row) for row in rows])


@router.get("/prescriptions", response_model=AdminPrescriptionListResponse)
def list_prescriptions(
    search: str | None = Query(default=None),
    cv_status: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminPrescriptionListResponse:
    stmt = select(Prescription)
    count_stmt = select(func.count(Prescription.prescription_id))
    if search:
        pattern = f"%{search.strip().lower()}%"
        condition = or_(func.lower(User.name).like(pattern), func.lower(User.email).like(pattern))
        if search.strip().isdigit():
            condition = or_(condition, Prescription.prescription_id == int(search.strip()))
        stmt = stmt.join(User, User.user_id == Prescription.patient_id).where(condition)
        count_stmt = count_stmt.join(User, User.user_id == Prescription.patient_id).where(condition)
    if cv_status:
        stmt = stmt.where(Prescription.cv_verification_status == cv_status.upper())
        count_stmt = count_stmt.where(Prescription.cv_verification_status == cv_status.upper())
    if review_status:
        presc_ids = select(VerificationLog.prescription_id).where(VerificationLog.status == review_status.upper())
        stmt = stmt.where(Prescription.prescription_id.in_(presc_ids))
        count_stmt = count_stmt.where(Prescription.prescription_id.in_(presc_ids))
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.order_by(Prescription.uploaded_at.desc()).offset((page - 1) * limit).limit(limit)).unique().scalars().all()
    return AdminPrescriptionListResponse(meta=PaginatedMeta(total=total, page=page, limit=limit, pages=max(1, math.ceil(total / limit))), results=[_admin_prescription(db, row) for row in rows])


@router.get("/prescriptions/{prescription_id}", response_model=AdminPrescriptionResponse)
def get_prescription(
    prescription_id: int,
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminPrescriptionResponse:
    row = db.execute(select(Prescription).where(Prescription.prescription_id == prescription_id)).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prescription not found")
    return _admin_prescription(db, row)


@router.get("/orders", response_model=AdminOrderListResponse)
def list_orders(
    search: str | None = Query(default=None),
    status: str | None = Query(default=None),
    fulfillment: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminOrderListResponse:
    stmt = select(Order).options(selectinload(Order.items).selectinload(OrderItem.medicine), selectinload(Order.patient), selectinload(Order.pharmacy))
    count_stmt = select(func.count(Order.order_id))
    if search:
        pattern = f"%{search.strip().lower()}%"
        condition = or_(func.lower(User.name).like(pattern), func.lower(Pharmacy.pharmacy_name).like(pattern))
        if search.strip().isdigit():
            condition = or_(condition, Order.order_id == int(search.strip()))
        stmt = stmt.join(User, User.user_id == Order.patient_id).join(Pharmacy, Pharmacy.pharmacy_id == Order.pharmacy_id).where(condition)
        count_stmt = count_stmt.join(User, User.user_id == Order.patient_id).join(Pharmacy, Pharmacy.pharmacy_id == Order.pharmacy_id).where(condition)
    if status:
        stmt = stmt.where(Order.order_status == status.upper())
        count_stmt = count_stmt.where(Order.order_status == status.upper())
    if fulfillment:
        stmt = stmt.where(Order.fulfillment_type == fulfillment.upper())
        count_stmt = count_stmt.where(Order.fulfillment_type == fulfillment.upper())
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.order_by(Order.created_at.desc()).offset((page - 1) * limit).limit(limit)).unique().scalars().all()
    return AdminOrderListResponse(meta=PaginatedMeta(total=total, page=page, limit=limit, pages=max(1, math.ceil(total / limit))), results=[_admin_order(row) for row in rows])


@router.get("/orders/{order_id}", response_model=AdminOrderResponse)
def get_order(
    order_id: int,
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminOrderResponse:
    row = db.execute(select(Order).options(selectinload(Order.items).selectinload(OrderItem.medicine), selectinload(Order.patient), selectinload(Order.pharmacy)).where(Order.order_id == order_id)).unique().scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    return _admin_order(row)


@router.get("/analytics", response_model=AdminAnalyticsResponse)
def get_analytics(
    months: int = Query(default=12, ge=1, le=24),
    current_user: User = Depends(require_global_admin),
    db: Session = Depends(get_db),
) -> AdminAnalyticsResponse:
    return AdminAnalyticsResponse(
        total_registrations=_count(db, User.user_id),
        users_by_month=_monthly_counts(db, User.user_id, User.created_at, months),
        pharmacies_by_month=_joined_monthly_counts(db, Pharmacy.pharmacy_id, User.created_at, User, User.user_id == Pharmacy.user_id, months),
        doctors_by_month=_joined_monthly_counts(db, Doctor.doctor_id, User.created_at, User, User.user_id == Doctor.user_id, months),
        prescriptions_by_status=[
            {"status": status, "count": count}
            for status, count in db.execute(
                select(Prescription.cv_verification_status, func.count(Prescription.prescription_id))
                .group_by(Prescription.cv_verification_status)
            ).all()
        ],
        orders_by_status=[
            {"status": status, "count": count}
            for status, count in db.execute(
                select(Order.order_status, func.count(Order.order_id))
                .group_by(Order.order_status)
            ).all()
        ],
    )
