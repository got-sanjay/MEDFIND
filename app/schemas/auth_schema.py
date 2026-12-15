from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class UserRegisterRequest(BaseModel):
    name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Full legal name of the user",
        examples=["John Doe"],
    )
    email: EmailStr = Field(
        ...,
        max_length=150,
        description="Unique contact email address",
        examples=["john.doe@example.com"],
    )
    phone_number: str = Field(
        ...,
        min_length=7,
        max_length=20,
        description="Contact phone number with area/country code",
        examples=["+15551234567"],
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=64,
        description="Plain-text password (minimum 8 characters)",
        examples=["SecurePassw0rd!"],
    )
    confirm_password: str = Field(
        ...,
        min_length=8,
        max_length=64,
        description="Must match the password",
    )
    role: Literal["PATIENT", "DOCTOR", "PHARMACY"] = Field(
        default="PATIENT",
        description="Public registration account role",
        examples=["PATIENT"],
    )
    license_number: str | None = Field(default=None, min_length=2, max_length=100)
    specialization: str | None = Field(default=None, min_length=2, max_length=100)
    hospital_name: str | None = Field(default=None, min_length=2, max_length=150)
    hospital_registration_number: str | None = Field(default=None, min_length=2, max_length=100)
    hospital_address: str | None = Field(default=None, min_length=5, max_length=500)
    hospital_city: str | None = Field(default=None, min_length=2, max_length=100)
    hospital_state: str | None = Field(default=None, min_length=2, max_length=100)
    hospital_contact_email: EmailStr | None = None
    pharmacy_name: str | None = Field(default=None, min_length=2, max_length=150)
    pharmacy_address: str | None = Field(default=None, min_length=5, max_length=500)
    pharmacy_city: str | None = Field(default=None, min_length=2, max_length=100)
    pharmacy_state: str | None = Field(default=None, min_length=2, max_length=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    otp_challenge_id: str = Field(..., min_length=36, max_length=36)
    otp_code: str = Field(..., pattern=r"^\d{6}$")

    @model_validator(mode="after")
    def validate_role_profile(self) -> "UserRegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Password and confirmation do not match")
        if self.role == "DOCTOR":
            required = (
                "license_number",
                "specialization",
                "hospital_name",
                "hospital_registration_number",
                "hospital_address",
                "hospital_city",
                "hospital_state",
                "hospital_contact_email",
            )
            missing = [name for name in required if getattr(self, name) is None]
            if missing:
                raise ValueError("Doctor registration requires license, specialization, and hospital details")
        elif self.role == "PHARMACY":
            required = (
                "pharmacy_name",
                "license_number",
                "pharmacy_address",
                "pharmacy_city",
                "pharmacy_state",
                "latitude",
                "longitude",
            )
            missing = [name for name in required if getattr(self, name) is None]
            if missing:
                raise ValueError("Pharmacy registration requires name, license, address, and coordinates")
        return self


class RegistrationOTPRequest(BaseModel):
    channel: Literal["email", "sms"]
    email: EmailStr
    phone_number: str = Field(..., min_length=7, max_length=20)


class RegistrationOTPResponse(BaseModel):
    challenge_id: str
    expires_in_seconds: int
    resend_after_seconds: int


class UserLoginRequest(BaseModel):
    email: EmailStr = Field(
        ...,
        max_length=150,
        description="Registered email address",
        examples=["john.doe@example.com"],
    )
    password: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="User password",
        examples=["SecurePassw0rd!"],
    )


class TokenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    access_token: str = Field(..., description="Signed JSON Web Token")
    token_type: str = Field(default="bearer", description="Token type schema")
    role: str = Field(..., description="Role assigned to the user")
    user_id: int = Field(..., description="Primary identifier of the authenticated user")
