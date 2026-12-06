from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_role
from app.database import get_db
from app.models.patient_address import PatientAddress
from app.models.user import User
from app.schemas.patient_schema import (
    PatientAddressCreateRequest,
    PatientAddressResponse,
    PatientProfileResponse,
    PatientProfileUpdateRequest,
)

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.get(
    "/me/profile",
    response_model=PatientProfileResponse,
    summary="Get the current patient's contact and delivery details",
)
def get_patient_profile(
    current_user: User = Depends(require_role(["PATIENT"])),
) -> PatientProfileResponse:
    return PatientProfileResponse.model_validate(current_user)


@router.put(
    "/me/profile",
    response_model=PatientProfileResponse,
    summary="Update the current patient's contact and delivery details",
)
def update_patient_profile(
    profile_in: PatientProfileUpdateRequest,
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> PatientProfileResponse:
    phone_stmt = select(User.user_id).where(
        User.phone_number == profile_in.phone_number,
        User.user_id != current_user.user_id,
    )
    if db.execute(phone_stmt).scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This phone number is already associated with another account.",
        )

    current_user.name = profile_in.name
    current_user.phone_number = profile_in.phone_number
    current_user.address_line1 = profile_in.address_line1 or None
    current_user.address_line2 = profile_in.address_line2 or None
    current_user.city = profile_in.city or None
    current_user.state = profile_in.state or None
    current_user.postal_code = profile_in.postal_code or None
    db.commit()
    db.refresh(current_user)
    return PatientProfileResponse.model_validate(current_user)


@router.get(
    "/me/addresses",
    response_model=list[PatientAddressResponse],
    summary="List saved delivery addresses for the current patient",
)
def get_patient_addresses(
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> list[PatientAddressResponse]:
    addresses = db.execute(
        select(PatientAddress)
        .where(PatientAddress.patient_id == current_user.user_id)
        .order_by(PatientAddress.address_id)
    ).scalars().all()
    return [PatientAddressResponse.model_validate(address) for address in addresses]


@router.post(
    "/me/addresses",
    response_model=PatientAddressResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a delivery address for the current patient",
)
def create_patient_address(
    address_in: PatientAddressCreateRequest,
    current_user: User = Depends(require_role(["PATIENT"])),
    db: Session = Depends(get_db),
) -> PatientAddressResponse:
    address = PatientAddress(
        patient_id=current_user.user_id,
        label=address_in.label,
        address_line1=address_in.address_line1,
        address_line2=address_in.address_line2,
        city=address_in.city,
        state=address_in.state,
        postal_code=address_in.postal_code,
    )
    db.add(address)
    db.commit()
    db.refresh(address)
    return PatientAddressResponse.model_validate(address)
