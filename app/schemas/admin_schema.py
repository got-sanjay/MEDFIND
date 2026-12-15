from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, model_validator


class AdminIdentity(BaseModel):
    name: str
    email: str
    is_global_admin: bool = True
    region_city: str | None = None
    region_state: str | None = None


class AdminTotals(BaseModel):
    users: int | None
    pharmacies: int
    doctors: int
    prescriptions: int | None
    orders: int | None


class MonthlyCount(BaseModel):
    month: str  # "YYYY-MM"
    count: int


class ActivityItem(BaseModel):
    id: str
    type: Literal["USER_REGISTERED", "PRESCRIPTION_UPLOADED", "PRESCRIPTION_REVIEWED", "ORDER_PLACED"]
    title: str
    detail: str
    occurred_at: datetime


class PendingCounts(BaseModel):
    doctor_accounts: int
    pharmacy_accounts: int
    prescriptions: int | None


class PendingAccount(BaseModel):
    user_id: int
    name: str
    role: str
    created_at: datetime


class PendingPrescription(BaseModel):
    prescription_id: int
    uploaded_at: datetime


class AdminOverviewResponse(BaseModel):
    admin: AdminIdentity
    totals: AdminTotals
    active_accounts: int = 0
    inactive_accounts: int = 0
    registrations_by_month: list[MonthlyCount]
    pharmacy_registrations_by_month: list[MonthlyCount] = Field(default_factory=list)
    doctor_registrations_by_month: list[MonthlyCount] = Field(default_factory=list)
    prescriptions_by_month: list[MonthlyCount] = Field(default_factory=list)
    orders_by_month: list[MonthlyCount]
    recent_activity: list[ActivityItem]
    pending: PendingCounts
    pending_accounts: list[PendingAccount]
    pending_prescriptions: list[PendingPrescription]


class PaginatedMeta(BaseModel):
    total: int
    page: int
    limit: int
    pages: int


class AdminUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: int
    name: str
    email: str
    phone_number: str
    role: str
    is_verified: int
    is_active: int
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    created_at: datetime


class AdminUserListResponse(BaseModel):
    meta: PaginatedMeta
    results: list[AdminUserResponse]


class RegionalAdminCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone_number: str = Field(min_length=7, max_length=20)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    password: SecretStr = Field(min_length=8, max_length=64)
    confirm_password: SecretStr = Field(min_length=8, max_length=64)

    @model_validator(mode="after")
    def validate_passwords(self) -> "RegionalAdminCreateRequest":
        if self.password.get_secret_value() != self.confirm_password.get_secret_value():
            raise ValueError("Password and confirmation do not match")
        return self


class RegionalAdminCreateResponse(BaseModel):
    user_id: int
    name: str
    email: str
    city: str
    state: str


class AdminUserUpdateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=3, max_length=150)
    phone_number: str = Field(min_length=7, max_length=20)
    role: Literal["PATIENT", "DOCTOR", "PHARMACY", "ADMIN"]
    address_line1: str | None = Field(default=None, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)


class AccountStatusRequest(BaseModel):
    is_active: bool


class VerificationRequest(BaseModel):
    approved: bool
    remarks: str | None = Field(default=None, max_length=1000)


class AdminPharmacyResponse(BaseModel):
    pharmacy_id: int
    user_id: int
    pharmacy_name: str
    owner_name: str
    email: str
    phone_number: str
    address: str
    city: str | None = None
    state: str | None = None
    license_number: str
    latitude: Decimal
    longitude: Decimal
    registration_date: datetime
    verification_status: str
    is_active: int
    inventory_count: int | None = 0
    order_count: int | None = 0


class AdminPharmacyListResponse(BaseModel):
    meta: PaginatedMeta
    results: list[AdminPharmacyResponse]


class AdminPharmacyUpdateRequest(BaseModel):
    pharmacy_name: str = Field(min_length=2, max_length=150)
    license_number: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=5, max_length=500)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    latitude: Decimal
    longitude: Decimal


class AdminDoctorResponse(BaseModel):
    doctor_id: int
    user_id: int
    name: str
    email: str
    phone_number: str
    specialization: str
    license_number: str
    hospital_name: str
    hospital_address: str
    hospital_city: str | None = None
    hospital_state: str | None = None
    registration_date: datetime
    verification_status: str
    is_active: int


class AdminDoctorListResponse(BaseModel):
    meta: PaginatedMeta
    results: list[AdminDoctorResponse]


class AdminDoctorUpdateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    specialization: str = Field(min_length=2, max_length=100)
    license_number: str = Field(min_length=2, max_length=100)
    hospital_name: str = Field(min_length=2, max_length=150)
    hospital_address: str = Field(min_length=5, max_length=500)
    hospital_city: str = Field(min_length=2, max_length=100)
    hospital_state: str = Field(min_length=2, max_length=100)


class AdminInventoryItem(BaseModel):
    inventory_id: int
    medicine_id: int
    medicine_name: str
    batch_number: str
    stock_quantity: int
    unit_price: Decimal
    expiry_date: date | None = None
    reorder_threshold: int


class AdminPrescriptionResponse(BaseModel):
    prescription_id: int
    patient_id: int
    patient_name: str
    patient_email: str
    image_url: str
    cv_verification_status: str
    cv_confidence_score: Decimal | None = None
    cv_extracted_text: str | None = None
    uploaded_at: datetime
    assigned_doctor: str | None = None
    review_status: str | None = None
    review_remarks: str | None = None
    reviewed_at: datetime | None = None


class AdminPrescriptionListResponse(BaseModel):
    meta: PaginatedMeta
    results: list[AdminPrescriptionResponse]


class AdminOrderItem(BaseModel):
    medicine_id: int
    medicine_name: str
    quantity: int
    price_at_booking: Decimal


class AdminOrderResponse(BaseModel):
    order_id: int
    patient_id: int
    patient_name: str
    pharmacy_id: int
    pharmacy_name: str
    prescription_id: int | None = None
    fulfillment_type: str
    total_amount: Decimal
    order_status: str
    created_at: datetime
    items: list[AdminOrderItem] = Field(default_factory=list)


class AdminOrderListResponse(BaseModel):
    meta: PaginatedMeta
    results: list[AdminOrderResponse]


class AdminAnalyticsResponse(BaseModel):
    total_registrations: int
    users_by_month: list[MonthlyCount]
    pharmacies_by_month: list[MonthlyCount]
    doctors_by_month: list[MonthlyCount]
    prescriptions_by_status: list[dict]
    orders_by_status: list[dict]
