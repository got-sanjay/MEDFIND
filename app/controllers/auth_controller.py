from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, get_password_hash, verify_password
from app.database import get_db
from app.models.user import User
from app.schemas.auth_schema import TokenResponse, UserLoginRequest, UserRegisterRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])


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
    # 1. Verify email and phone_number uniqueness
    stmt = select(User).where(
        or_(
            User.email == user_in.email.lower().strip(),
            User.phone_number == user_in.phone_number.strip(),
        )
    )
    existing_user = db.execute(stmt).scalar_one_or_none()

    if existing_user:
        if existing_user.email == user_in.email.lower().strip():
            detail = f"An account with this {user_in.email.lower().strip()} address already exists."
        else:
            detail = f"An account with this {user_in.phone_number.strip()} phone number already exists."
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
        )

    # 2. Hash password and persist user
    hashed_password = get_password_hash(user_in.password)
    new_user = User(
        name=user_in.name.strip(),
        email=user_in.email.lower().strip(),
        phone_number=user_in.phone_number.strip(),
        password_hash=hashed_password,
        role=user_in.role,
        is_verified=0,
    )
    db.add(new_user)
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
