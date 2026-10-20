from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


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
    role: Literal["PATIENT", "DOCTOR", "PHARMACY", "ADMIN"] = Field(
        default="PATIENT",
        description="System role governing access permissions",
        examples=["PATIENT"],
    )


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
