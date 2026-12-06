from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class PatientAddress(Base):
    __tablename__ = "PATIENT_ADDRESSES"

    address_id: Mapped[int] = mapped_column("ADDRESS_ID", Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(
        "PATIENT_ID",
        Integer,
        ForeignKey("USERS.USER_ID", ondelete="CASCADE"),
        nullable=False,
    )
    label: Mapped[str] = mapped_column("ADDRESS_LABEL", String(50), nullable=False, default="Home")
    address_line1: Mapped[str] = mapped_column("ADDRESS_LINE1", String(255), nullable=False)
    address_line2: Mapped[str | None] = mapped_column("ADDRESS_LINE2", String(255), nullable=True)
    city: Mapped[str] = mapped_column("CITY", String(100), nullable=False)
    state: Mapped[str] = mapped_column("STATE", String(100), nullable=False)
    postal_code: Mapped[str] = mapped_column("POSTAL_CODE", String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime, server_default=func.now(), nullable=False)

    __table_args__ = (Index("IDX_PATIENT_ADDRESSES_PATIENT", "PATIENT_ID"),)

    patient: Mapped["User"] = relationship("User", back_populates="patient_addresses")
