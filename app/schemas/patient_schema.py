from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class PatientProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    name: str
    email: EmailStr
    phone_number: str
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None


class PatientProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=2, max_length=100)
    phone_number: str = Field(..., min_length=7, max_length=20)
    address_line1: str | None = Field(default=None, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)

    @field_validator("address_line1", "address_line2", "city", "state", "postal_code", mode="before")
    @classmethod
    def normalize_blank_address_fields(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class PatientAddressCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    label: str = Field(default="Home", min_length=1, max_length=50)
    address_line1: str = Field(..., min_length=1, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str = Field(..., min_length=1, max_length=100)
    state: str = Field(..., min_length=1, max_length=100)
    postal_code: str = Field(..., min_length=3, max_length=20)

    @field_validator("address_line2", mode="before")
    @classmethod
    def normalize_blank_address_line2(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class PatientAddressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    address_id: int
    patient_id: int
    label: str
    address_line1: str
    address_line2: str | None
    city: str
    state: str
    postal_code: str
