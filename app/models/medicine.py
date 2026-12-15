from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.order import Order, OrderItem
    from app.models.user import User


class Pharmacy(Base):
    __tablename__ = "PHARMACIES"

    pharmacy_id: Mapped[int] = mapped_column("PHARMACY_ID", Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        "USER_ID",
        Integer,
        ForeignKey("USERS.USER_ID", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    pharmacy_name: Mapped[str] = mapped_column("PHARMACY_NAME", String(150), nullable=False)
    license_number: Mapped[str] = mapped_column("LICENSE_NUMBER", String(100), unique=True, nullable=False)
    latitude: Mapped[Decimal] = mapped_column("LATITUDE", Numeric(10, 8), nullable=False)
    longitude: Mapped[Decimal] = mapped_column("LONGITUDE", Numeric(11, 8), nullable=False)
    address: Mapped[str] = mapped_column("ADDRESS", String(500), nullable=False)
    city: Mapped[str | None] = mapped_column("CITY", String(100), nullable=True)
    state: Mapped[str | None] = mapped_column("STATE", String(100), nullable=True)
    is_active: Mapped[int] = mapped_column("IS_ACTIVE", SmallInteger, default=1, nullable=False)

    __table_args__ = (
        CheckConstraint("is_active IN (0, 1)", name="chk_pharmacies_active"),
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="pharmacy_profile")
    inventory: Mapped[list["PharmacyInventory"]] = relationship(
        "PharmacyInventory",
        back_populates="pharmacy",
        cascade="all, delete-orphan",
    )
    orders: Mapped[list["Order"]] = relationship(
        "Order",
        back_populates="pharmacy",
        cascade="all, delete-orphan",
    )


class Medicine(Base):
    __tablename__ = "MEDICINES"

    medicine_id: Mapped[int] = mapped_column("MEDICINE_ID", Integer, primary_key=True, autoincrement=True)
    brand_name: Mapped[str] = mapped_column("BRAND_NAME", String(150), nullable=False)
    generic_name: Mapped[str] = mapped_column("GENERIC_NAME", String(150), nullable=False)
    category: Mapped[str] = mapped_column("CATEGORY", String(100), nullable=False)
    is_scheduled_drug: Mapped[int] = mapped_column("IS_SCHEDULED_DRUG", SmallInteger, default=0, nullable=False)
    formulation_strength: Mapped[str | None] = mapped_column("FORMULATION_STRENGTH", String(50), nullable=True)
    salt_composition: Mapped[str | None] = mapped_column("SALT_COMPOSITION", String(255), nullable=True)

    __table_args__ = (
        CheckConstraint("is_scheduled_drug IN (0, 1)", name="chk_meds_scheduled"),
        Index("idx_meds_brand", "BRAND_NAME"),
        Index("idx_meds_generic", "GENERIC_NAME"),
        Index("idx_meds_salt", "SALT_COMPOSITION"),
    )

    # Relationships
    inventory_items: Mapped[list["PharmacyInventory"]] = relationship(
        "PharmacyInventory",
        back_populates="medicine",
        cascade="all, delete-orphan",
    )
    order_items: Mapped[list["OrderItem"]] = relationship(
        "OrderItem",
        back_populates="medicine",
        cascade="all, delete-orphan",
    )


class PharmacyInventory(Base):
    __tablename__ = "PHARMACY_INVENTORY"

    inventory_id: Mapped[int] = mapped_column("INVENTORY_ID", Integer, primary_key=True, autoincrement=True)
    pharmacy_id: Mapped[int] = mapped_column(
        "PHARMACY_ID",
        Integer,
        ForeignKey("PHARMACIES.PHARMACY_ID", ondelete="CASCADE"),
        nullable=False,
    )
    medicine_id: Mapped[int] = mapped_column(
        "MEDICINE_ID",
        Integer,
        ForeignKey("MEDICINES.MEDICINE_ID", ondelete="CASCADE"),
        nullable=False,
    )
    stock_quantity: Mapped[int] = mapped_column("STOCK_QUANTITY", Integer, default=0, nullable=False)
    batch_number: Mapped[str] = mapped_column("BATCH_NUMBER", String(50), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column("UNIT_PRICE", Numeric(10, 2), nullable=False)
    expiry_date: Mapped[date | None] = mapped_column("EXPIRY_DATE", Date, nullable=True)
    reorder_threshold: Mapped[int] = mapped_column("REORDER_THRESHOLD", Integer, default=10, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        "UPDATED_AT",
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint("stock_quantity >= 0", name="chk_inv_stock"),
        CheckConstraint("unit_price >= 0", name="chk_inv_price"),
        CheckConstraint("reorder_threshold >= 0", name="chk_inv_reorder"),
        UniqueConstraint("PHARMACY_ID", "MEDICINE_ID", "BATCH_NUMBER", name="uq_pharmacy_batch"),
    )

    # Relationships
    pharmacy: Mapped[Pharmacy] = relationship("Pharmacy", back_populates="inventory")
    medicine: Mapped[Medicine] = relationship("Medicine", back_populates="inventory_items")
