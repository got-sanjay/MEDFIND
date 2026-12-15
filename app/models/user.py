from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.medicine import Pharmacy
    from app.models.order import Order, Prescription, VerificationLog
    from app.models.patient_address import PatientAddress


class User(Base):
    __tablename__ = "USERS"

    user_id: Mapped[int] = mapped_column("USER_ID", Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column("NAME", String(100), nullable=False)
    email: Mapped[str] = mapped_column("EMAIL", String(150), unique=True, index=True, nullable=False)
    phone_number: Mapped[str] = mapped_column("PHONE_NUMBER", String(20), nullable=False)
    password_hash: Mapped[str] = mapped_column("PASSWORD_HASH", String(255), nullable=False)
    role: Mapped[str] = mapped_column("ROLE", String(20), nullable=False)
    is_verified: Mapped[int] = mapped_column("IS_VERIFIED", SmallInteger, default=0, nullable=False)
    is_active: Mapped[int] = mapped_column("IS_ACTIVE", SmallInteger, default=1, nullable=False)
    address_line1: Mapped[str | None] = mapped_column("ADDRESS_LINE1", String(255), nullable=True)
    address_line2: Mapped[str | None] = mapped_column("ADDRESS_LINE2", String(255), nullable=True)
    city: Mapped[str | None] = mapped_column("CITY", String(100), nullable=True)
    state: Mapped[str | None] = mapped_column("STATE", String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column("POSTAL_CODE", String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime, server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("role IN ('PATIENT', 'DOCTOR', 'PHARMACY', 'ADMIN')", name="chk_users_role"),
        CheckConstraint("is_verified IN (0, 1)", name="chk_users_verified"),
        CheckConstraint("is_active IN (0, 1)", name="chk_users_active"),
    )

    # Relationships
    doctor_profile: Mapped["Doctor | None"] = relationship(
        "Doctor",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    pharmacy_profile: Mapped["Pharmacy | None"] = relationship(
        "Pharmacy",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    prescriptions: Mapped[list["Prescription"]] = relationship(
        "Prescription",
        back_populates="patient",
        cascade="all, delete-orphan",
    )
    orders: Mapped[list["Order"]] = relationship(
        "Order",
        back_populates="patient",
        cascade="all, delete-orphan",
    )
    patient_addresses: Mapped[list["PatientAddress"]] = relationship(
        "PatientAddress",
        back_populates="patient",
        cascade="all, delete-orphan",
    )


class Hospital(Base):
    __tablename__ = "HOSPITALS"

    hospital_id: Mapped[int] = mapped_column("HOSPITAL_ID", Integer, primary_key=True, autoincrement=True)
    hospital_name: Mapped[str] = mapped_column("HOSPITAL_NAME", String(150), nullable=False)
    reg_number: Mapped[str] = mapped_column("REG_NUMBER", String(100), unique=True, nullable=False)
    address: Mapped[str] = mapped_column("ADDRESS", String(500), nullable=False)
    contact_email: Mapped[str] = mapped_column("CONTACT_EMAIL", String(150), nullable=False)
    city: Mapped[str | None] = mapped_column("CITY", String(100), nullable=True)
    state: Mapped[str | None] = mapped_column("STATE", String(100), nullable=True)

    # Relationships
    doctors: Mapped[list["Doctor"]] = relationship(
        "Doctor",
        back_populates="hospital",
        cascade="all, delete-orphan",
    )
    verification_logs: Mapped[list["VerificationLog"]] = relationship(
        "VerificationLog",
        back_populates="hospital",
    )


class Doctor(Base):
    __tablename__ = "DOCTORS"

    doctor_id: Mapped[int] = mapped_column("DOCTOR_ID", Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        "USER_ID",
        Integer,
        ForeignKey("USERS.USER_ID", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    hospital_id: Mapped[int] = mapped_column(
        "HOSPITAL_ID",
        Integer,
        ForeignKey("HOSPITALS.HOSPITAL_ID", ondelete="CASCADE"),
        nullable=False,
    )
    license_number: Mapped[str] = mapped_column("LICENSE_NUMBER", String(100), unique=True, nullable=False)
    specialization: Mapped[str] = mapped_column("SPECIALIZATION", String(100), nullable=False)

    # Relationships
    user: Mapped[User] = relationship("User", back_populates="doctor_profile")
    hospital: Mapped[Hospital] = relationship("Hospital", back_populates="doctors")
    verification_logs: Mapped[list["VerificationLog"]] = relationship(
        "VerificationLog",
        back_populates="doctor",
    )
