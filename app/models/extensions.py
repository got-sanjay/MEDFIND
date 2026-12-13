from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.medicine import Medicine, Pharmacy
    from app.models.order import Prescription


class PrescriptionToken(Base):
    __tablename__ = "PRESCRIPTION_TOKENS"

    token_id: Mapped[int] = mapped_column("TOKEN_ID", Integer, primary_key=True, autoincrement=True)
    prescription_id: Mapped[int] = mapped_column(
        "PRESCRIPTION_ID",
        Integer,
        ForeignKey("PRESCRIPTIONS.PRESCRIPTION_ID", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column("TOKEN_HASH", String(64), unique=True, nullable=False)
    is_consumed: Mapped[int] = mapped_column("IS_CONSUMED", SmallInteger, default=0, nullable=False)
    dispensed_at: Mapped[datetime | None] = mapped_column("DISPENSED_AT", DateTime, nullable=True)
    dispensed_pharmacy_id: Mapped[int | None] = mapped_column(
        "DISPENSED_PHARMACY_ID",
        Integer,
        ForeignKey("PHARMACIES.PHARMACY_ID", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint("is_consumed IN (0, 1)", name="chk_token_consumed"),
    )

    # Relationships
    prescription: Mapped["Prescription"] = relationship("Prescription", backref="token")
    dispensed_pharmacy: Mapped["Pharmacy | None"] = relationship("Pharmacy")


class DrugInteraction(Base):
    __tablename__ = "DRUG_INTERACTIONS"

    interaction_id: Mapped[int] = mapped_column("INTERACTION_ID", Integer, primary_key=True, autoincrement=True)
    medicine_id_a: Mapped[int] = mapped_column(
        "MEDICINE_ID_A",
        Integer,
        ForeignKey("MEDICINES.MEDICINE_ID", ondelete="CASCADE"),
        nullable=False,
    )
    medicine_id_b: Mapped[int] = mapped_column(
        "MEDICINE_ID_B",
        Integer,
        ForeignKey("MEDICINES.MEDICINE_ID", ondelete="CASCADE"),
        nullable=False,
    )
    severity_level: Mapped[str] = mapped_column("SEVERITY_LEVEL", String(20), nullable=False)
    clinical_warning: Mapped[str] = mapped_column("CLINICAL_WARNING", Text, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "severity_level IN ('MILD', 'MODERATE', 'SEVERE')",
            name="chk_interaction_severity",
        ),
        UniqueConstraint("MEDICINE_ID_A", "MEDICINE_ID_B", name="uq_medicine_interaction_pair"),
    )

    # Relationships
    medicine_a: Mapped["Medicine"] = relationship("Medicine", foreign_keys=[medicine_id_a])
    medicine_b: Mapped["Medicine"] = relationship("Medicine", foreign_keys=[medicine_id_b])
