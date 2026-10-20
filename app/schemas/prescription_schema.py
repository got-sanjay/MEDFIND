from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class VerificationLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    verification_id: int = Field(..., description="Audit log ID")
    prescription_id: int = Field(..., description="Prescription identifier")
    doctor_id: int | None = Field(default=None, description="Doctor who verified the prescription")
    hospital_id: int | None = Field(default=None, description="Hospital identifier")
    status: str = Field(..., description="Verification status (e.g. APPROVED, REJECTED)")
    remarks: str | None = Field(default=None, description="Doctor verification remarks")
    verified_at: datetime | None = Field(default=None, description="Timestamp of verification")


class PrescriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    prescription_id: int = Field(..., description="Prescription unique identifier")
    patient_id: int = Field(..., description="Patient user ID")
    image_url: str = Field(..., description="Stored prescription image location/URL")
    cv_extracted_text: str | None = Field(default=None, description="OCR text extracted from prescription")
    cv_confidence_score: Decimal | None = Field(default=None, description="Computer Vision confidence score")
    cv_verification_status: str = Field(..., description="CV validation status (PENDING, PASSED, FLAGGED_SUSPICIOUS, UNREADABLE)")
    detected_doctor_reg: str | None = Field(default=None, description="Doctor registration number detected")
    detected_hospital_name: str | None = Field(default=None, description="Hospital name detected")
    uploaded_at: datetime = Field(..., description="Prescription upload timestamp")
    verification_logs: list[VerificationLogResponse] = Field(
        default_factory=list,
        description="Doctor verification audit history",
    )


class PrescriptionPaginationResponse(BaseModel):
    total_prescriptions: int = Field(..., description="Total prescriptions matching filter criteria")
    page: int = Field(..., description="Current page number")
    limit: int = Field(..., description="Items per page limit")
    results: list[PrescriptionResponse] = Field(
        ...,
        description="Paginated list of prescription records",
    )


class PrescriptionVerificationUpdateRequest(BaseModel):
    status: Literal["APPROVED", "REJECTED"] = Field(
        ...,
        description="New verification status decided by the doctor",
    )
    remarks: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Mandatory clinical/validation remarks from the verifying doctor",
        examples=["Prescription confirmed with hospital records and valid doctor registration."],
    )
