from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.medicine import Medicine, Pharmacy
    from app.models.user import Doctor, Hospital, User


class Prescription(Base):
    __tablename__ = "PRESCRIPTIONS"

    prescription_id: Mapped[int] = mapped_column("PRESCRIPTION_ID", Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(
        "PATIENT_ID",
        Integer,
        ForeignKey("USERS.USER_ID", ondelete="CASCADE"),
        nullable=False,
    )
    assigned_doctor_id: Mapped[int | None] = mapped_column(
        "ASSIGNED_DOCTOR_ID",
        Integer,
        ForeignKey("DOCTORS.DOCTOR_ID", ondelete="SET NULL"),
        nullable=True,
    )
    image_url: Mapped[str] = mapped_column("IMAGE_URL", String(500), nullable=False)
    cv_extracted_text: Mapped[str | None] = mapped_column("CV_EXTRACTED_TEXT", Text, nullable=True)
    cv_confidence_score: Mapped[Decimal | None] = mapped_column("CV_CONFIDENCE_SCORE", Numeric(5, 2), nullable=True)
    cv_verification_status: Mapped[str] = mapped_column(
        "CV_VERIFICATION_STATUS",
        String(30),
        default="PENDING",
        nullable=False,
    )
    detected_doctor_reg: Mapped[str | None] = mapped_column("DETECTED_DOCTOR_REG", String(100), nullable=True)
    detected_hospital_name: Mapped[str | None] = mapped_column("DETECTED_HOSPITAL_NAME", String(150), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column("UPLOADED_AT", DateTime, server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "cv_verification_status IN ('PENDING', 'PASSED', 'FLAGGED_SUSPICIOUS', 'UNREADABLE')",
            name="chk_presc_cv_status",
        ),
    )

    # Relationships
    patient: Mapped["User"] = relationship("User", back_populates="prescriptions")
    assigned_doctor_profile: Mapped["Doctor | None"] = relationship(
        "Doctor",
        foreign_keys=[assigned_doctor_id],
    )
    verification_logs: Mapped[list["VerificationLog"]] = relationship(
        "VerificationLog",
        back_populates="prescription",
        cascade="all, delete-orphan",
    )
    orders: Mapped[list["Order"]] = relationship(
        "Order",
        back_populates="prescription",
    )

    @property
    def assigned_doctor_name(self) -> str | None:
        if self.assigned_doctor_profile is None or self.assigned_doctor_profile.user is None:
            return None
        return self.assigned_doctor_profile.user.name


class VerificationLog(Base):
    __tablename__ = "VERIFICATION_LOGS"

    verification_id: Mapped[int] = mapped_column("VERIFICATION_ID", Integer, primary_key=True, autoincrement=True)
    prescription_id: Mapped[int] = mapped_column(
        "PRESCRIPTION_ID",
        Integer,
        ForeignKey("PRESCRIPTIONS.PRESCRIPTION_ID", ondelete="CASCADE"),
        nullable=False,
    )
    doctor_id: Mapped[int | None] = mapped_column(
        "DOCTOR_ID",
        Integer,
        ForeignKey("DOCTORS.DOCTOR_ID", ondelete="SET NULL"),
        nullable=True,
    )
    hospital_id: Mapped[int | None] = mapped_column(
        "HOSPITAL_ID",
        Integer,
        ForeignKey("HOSPITALS.HOSPITAL_ID", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column("STATUS", String(20), default="PENDING", nullable=False)
    remarks: Mapped[str | None] = mapped_column("REMARKS", String(1000), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column("VERIFIED_AT", DateTime, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'NOT_REQUIRED')",
            name="chk_verif_status",
        ),
    )

    # Relationships
    prescription: Mapped[Prescription] = relationship("Prescription", back_populates="verification_logs")
    doctor: Mapped["Doctor | None"] = relationship("Doctor", back_populates="verification_logs")
    hospital: Mapped["Hospital | None"] = relationship("Hospital", back_populates="verification_logs")


class Order(Base):
    __tablename__ = "ORDERS"

    order_id: Mapped[int] = mapped_column("ORDER_ID", Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(
        "PATIENT_ID",
        Integer,
        ForeignKey("USERS.USER_ID", ondelete="CASCADE"),
        nullable=False,
    )
    pharmacy_id: Mapped[int] = mapped_column(
        "PHARMACY_ID",
        Integer,
        ForeignKey("PHARMACIES.PHARMACY_ID", ondelete="CASCADE"),
        nullable=False,
    )
    prescription_id: Mapped[int | None] = mapped_column(
        "PRESCRIPTION_ID",
        Integer,
        ForeignKey("PRESCRIPTIONS.PRESCRIPTION_ID", ondelete="SET NULL"),
        nullable=True,
    )
    total_amount: Mapped[Decimal] = mapped_column("TOTAL_AMOUNT", Numeric(10, 2), nullable=False)
    order_status: Mapped[str] = mapped_column("ORDER_STATUS", String(30), default="PLACED", nullable=False)
    fulfillment_type: Mapped[str] = mapped_column(
        "FULFILLMENT_TYPE",
        String(20),
        default="PICKUP",
        server_default="PICKUP",
        nullable=False,
    )
    delivery_recipient_name: Mapped[str | None] = mapped_column(
        "DELIVERY_RECIPIENT_NAME", String(100), nullable=True
    )
    delivery_recipient_phone: Mapped[str | None] = mapped_column(
        "DELIVERY_RECIPIENT_PHONE", String(20), nullable=True
    )
    delivery_address: Mapped[str | None] = mapped_column("DELIVERY_ADDRESS", String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime, server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "order_status IN ('PLACED', 'READY_FOR_PICKUP', 'OUT_FOR_DELIVERY', 'COMPLETED', 'DELIVERED', 'CANCELLED')",
            name="chk_orders_status",
        ),
        CheckConstraint(
            "fulfillment_type IN ('PICKUP', 'DELIVERY')",
            name="chk_orders_fulfillment",
        ),
    )

    # Relationships
    patient: Mapped["User"] = relationship("User", back_populates="orders")
    pharmacy: Mapped["Pharmacy"] = relationship("Pharmacy", back_populates="orders")
    prescription: Mapped[Prescription | None] = relationship("Prescription", back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
    )


class OrderItem(Base):
    __tablename__ = "ORDER_ITEMS"

    order_item_id: Mapped[int] = mapped_column("ORDER_ITEM_ID", Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        "ORDER_ID",
        Integer,
        ForeignKey("ORDERS.ORDER_ID", ondelete="CASCADE"),
        nullable=False,
    )
    medicine_id: Mapped[int] = mapped_column(
        "MEDICINE_ID",
        Integer,
        ForeignKey("MEDICINES.MEDICINE_ID", ondelete="CASCADE"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column("QUANTITY", Integer, nullable=False)
    price_at_booking: Mapped[Decimal] = mapped_column("PRICE_AT_BOOKING", Numeric(10, 2), nullable=False)

    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_items_qty"),
    )

    # Relationships
    order: Mapped[Order] = relationship("Order", back_populates="items")
    medicine: Mapped["Medicine"] = relationship("Medicine", back_populates="order_items")
