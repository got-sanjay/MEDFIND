import hmac
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.database import get_db
from app.models.extensions import RegistrationOTP
from app.models.medicine import Pharmacy
from app.models.user import Doctor, Hospital, User
from app.schemas.auth_schema import (
    RegistrationOTPRequest,
    RegistrationOTPResponse,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
)
from app.services.registration_otp import create_otp_code, hash_otp, send_registration_otp

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register/otp",
    response_model=RegistrationOTPResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a one-time registration code by email or SMS",
)
def request_registration_otp(
    request: RegistrationOTPRequest,
    db: Session = Depends(get_db),
) -> RegistrationOTPResponse:
    destination = (
        str(request.email).lower().strip()
        if request.channel == "email"
        else request.phone_number.strip()
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    recent_challenge = db.scalar(
        select(RegistrationOTP)
        .where(
            RegistrationOTP.channel == request.channel,
            RegistrationOTP.destination == destination,
            RegistrationOTP.created_at
            >= now - timedelta(seconds=settings.REGISTRATION_OTP_RESEND_SECONDS),
        )
        .order_by(RegistrationOTP.created_at.desc())
        .limit(1)
    )
    if recent_challenge is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="A verification code was recently sent. Please wait before requesting another.",
        )

    challenge_id = str(uuid4())
    code = create_otp_code()
    send_registration_otp(request.channel, destination, code)
    db.add(
        RegistrationOTP(
            challenge_id=challenge_id,
            channel=request.channel,
            destination=destination,
            code_hash=hash_otp(challenge_id, code),
            created_at=now,
            expires_at=now + timedelta(minutes=settings.REGISTRATION_OTP_TTL_MINUTES),
        )
    )
    db.commit()
    return RegistrationOTPResponse(
        challenge_id=challenge_id,
        expires_in_seconds=settings.REGISTRATION_OTP_TTL_MINUTES * 60,
        resend_after_seconds=settings.REGISTRATION_OTP_RESEND_SECONDS,
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user and generate an access token",
)
def register(
    user_in: UserRegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    # Email is unique; phone numbers may be shared by multiple accounts.
    email = user_in.email.lower().strip()
    existing_user = db.scalar(select(User).where(User.email == email))
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"An account with this {email} address already exists.",
        )

    challenge = db.get(RegistrationOTP, user_in.otp_challenge_id)
    if challenge is None or challenge.consumed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code is invalid or has already been used. Request a new code.",
        )
    expected_destination = (
        email if challenge.channel == "email" else user_in.phone_number.strip()
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if challenge.destination != expected_destination or challenge.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code is expired or does not match the selected contact. Request a new code.",
        )
    if challenge.attempts >= 5:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many incorrect verification attempts. Request a new code.",
        )
    if not hmac.compare_digest(challenge.code_hash, hash_otp(challenge.challenge_id, user_in.otp_code)):
        challenge.attempts += 1
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect verification code. Check the code and try again.",
        )

    if user_in.role == "DOCTOR":
        assert user_in.license_number is not None
        if db.scalar(select(Doctor).where(Doctor.license_number == user_in.license_number.strip())):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A doctor account with license {user_in.license_number.strip()} already exists.",
            )
    elif user_in.role == "PHARMACY":
        assert user_in.license_number is not None
        if db.scalar(select(Pharmacy).where(Pharmacy.license_number == user_in.license_number.strip())):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A pharmacy account with license {user_in.license_number.strip()} already exists.",
            )

    consume_result = db.execute(
        update(RegistrationOTP)
        .where(
            RegistrationOTP.challenge_id == challenge.challenge_id,
            RegistrationOTP.consumed_at.is_(None),
            RegistrationOTP.attempts < 5,
            RegistrationOTP.code_hash == challenge.code_hash,
        )
        .values(consumed_at=now)
        .execution_options(synchronize_session=False)
    )
    if consume_result.rowcount != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code is invalid or has already been used. Request a new code.",
        )

    # 2. Hash password and persist user
    hashed_password = get_password_hash(user_in.password)
    new_user = User(
        name=user_in.name.strip(),
        email=email,
        phone_number=user_in.phone_number.strip(),
        password_hash=hashed_password,
        role=user_in.role,
        is_verified=1 if user_in.role == "PATIENT" else 0,
    )
    db.add(new_user)
    db.flush()

    if user_in.role == "DOCTOR":
        assert user_in.hospital_registration_number is not None
        assert user_in.hospital_name is not None
        assert user_in.hospital_address is not None
        assert user_in.hospital_city is not None
        assert user_in.hospital_state is not None
        assert user_in.hospital_contact_email is not None
        assert user_in.license_number is not None
        assert user_in.specialization is not None

        hospital = db.scalar(
            select(Hospital).where(
                Hospital.reg_number == user_in.hospital_registration_number.strip()
            )
        )
        if hospital is None:
            hospital = Hospital(
                hospital_name=user_in.hospital_name.strip(),
                reg_number=user_in.hospital_registration_number.strip(),
                address=user_in.hospital_address.strip(),
                contact_email=str(user_in.hospital_contact_email).lower().strip(),
                city=user_in.hospital_city.strip(),
                state=user_in.hospital_state.strip(),
            )
            db.add(hospital)
            db.flush()
        elif not hospital.city or not hospital.state:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This hospital has no assigned city and state. Ask a global administrator to update its location before registering.",
            )
        elif (
            hospital.city.casefold() != user_in.hospital_city.strip().casefold()
            or hospital.state.casefold() != user_in.hospital_state.strip().casefold()
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This hospital registration is already associated with a different city or state.",
            )

        db.add(
            Doctor(
                user_id=new_user.user_id,
                hospital_id=hospital.hospital_id,
                license_number=user_in.license_number.strip(),
                specialization=user_in.specialization.strip(),
            )
        )

    elif user_in.role == "PHARMACY":
        assert user_in.pharmacy_name is not None
        assert user_in.license_number is not None
        assert user_in.pharmacy_address is not None
        assert user_in.pharmacy_city is not None
        assert user_in.pharmacy_state is not None
        assert user_in.latitude is not None
        assert user_in.longitude is not None

        db.add(
            Pharmacy(
                user_id=new_user.user_id,
                pharmacy_name=user_in.pharmacy_name.strip(),
                license_number=user_in.license_number.strip(),
                latitude=Decimal(str(user_in.latitude)),
                longitude=Decimal(str(user_in.longitude)),
                address=user_in.pharmacy_address.strip(),
                city=user_in.pharmacy_city.strip(),
                state=user_in.pharmacy_state.strip(),
            )
        )

    db.commit()
    db.refresh(new_user)

    # 3. Generate access token with user_id and role claims
    token = create_access_token(user_id=new_user.user_id, role=new_user.role)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        role=new_user.role,
        user_id=new_user.user_id,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user credentials and issue an access token",
)
def login(
    credentials: UserLoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    # 1. Fetch user by email
    stmt = select(User).where(User.email == credentials.email.lower().strip())
    user = db.execute(stmt).scalar_one_or_none()

    # 2. Verify existence and password hash
    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.is_active != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    # 3. Generate access token with claims
    token = create_access_token(user_id=user.user_id, role=user.role)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        role=user.role,
        user_id=user.user_id,
    )
