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
    is_scheduled_drug: Mapped[int] = mapped_column("IS_SCHEDULED_DRUG", SmallInteger, default=0, nullable=False)
    formulation_label: Mapped[str | None] = mapped_column("FORMULATION_STRENGTH", String(50), nullable=True)

    __table_args__ = (
        CheckConstraint("is_scheduled_drug IN (0, 1)", name="chk_meds_scheduled"),
        Index("idx_meds_brand", "BRAND_NAME"),
    )

    # Relationships
    ingredient_links: Mapped[list["MedicineIngredient"]] = relationship(
        "MedicineIngredient",
        back_populates="medicine",
        cascade="all, delete-orphan",
        order_by="MedicineIngredient.component_order",
    )
    category_links: Mapped[list["MedicineCategoryLink"]] = relationship(
        "MedicineCategoryLink",
        back_populates="medicine",
        cascade="all, delete-orphan",
        order_by="MedicineCategoryLink.category_order",
    )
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

    @property
    def generic_name(self) -> str:
        return " + ".join(
            link.ingredient.ingredient_name
            for link in self.ingredient_links
            if link.component_role == "ACTIVE"
        )

    @property
    def salt_composition(self) -> str | None:
        components = [
            link.ingredient.ingredient_name
            for link in self.ingredient_links
            if link.component_role == "SALT"
        ]
        return " + ".join(components) or None

    @property
    def category(self) -> str:
        return " / ".join(link.category.category_name for link in self.category_links)

    @property
    def formulation_strength(self) -> str | None:
        active_components = [
            link for link in self.ingredient_links if link.component_role == "ACTIVE"
        ]
        if len(active_components) > 1 and all(
            link.component_strength for link in active_components
        ):
            return " / ".join(
                link.component_strength
                for link in active_components
                if link.component_strength is not None
            )
        return self.formulation_label


class Ingredient(Base):
    __tablename__ = "INGREDIENTS"

    ingredient_id: Mapped[int] = mapped_column("INGREDIENT_ID", Integer, primary_key=True, autoincrement=True)
    ingredient_name: Mapped[str] = mapped_column("INGREDIENT_NAME", String(150), nullable=False)
    ingredient_key: Mapped[str] = mapped_column("INGREDIENT_KEY", String(150), unique=True, nullable=False)

    medicine_links: Mapped[list["MedicineIngredient"]] = relationship(
        "MedicineIngredient",
        back_populates="ingredient",
        cascade="all, delete-orphan",
    )


class MedicineIngredient(Base):
    __tablename__ = "MEDICINE_INGREDIENTS"

    medicine_id: Mapped[int] = mapped_column(
        "MEDICINE_ID",
        Integer,
        ForeignKey("MEDICINES.MEDICINE_ID", ondelete="CASCADE"),
        primary_key=True,
    )
    component_role: Mapped[str] = mapped_column("COMPONENT_ROLE", String(10), primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(
        "INGREDIENT_ID",
        Integer,
        ForeignKey("INGREDIENTS.INGREDIENT_ID", ondelete="RESTRICT"),
        primary_key=True,
    )
    component_order: Mapped[int] = mapped_column("COMPONENT_ORDER", Integer, nullable=False)
    component_strength: Mapped[str | None] = mapped_column("COMPONENT_STRENGTH", String(50), nullable=True)

    __table_args__ = (
        CheckConstraint("COMPONENT_ROLE IN ('ACTIVE', 'SALT')", name="chk_medicine_component_role"),
        CheckConstraint("COMPONENT_ORDER >= 1", name="chk_medicine_component_order"),
        UniqueConstraint(
            "MEDICINE_ID",
            "COMPONENT_ROLE",
            "COMPONENT_ORDER",
            name="uq_medicine_component_order",
        ),
        Index("idx_medicine_ingredient_lookup", "COMPONENT_ROLE", "INGREDIENT_ID", "MEDICINE_ID"),
    )

    medicine: Mapped[Medicine] = relationship("Medicine", back_populates="ingredient_links")
    ingredient: Mapped[Ingredient] = relationship("Ingredient", back_populates="medicine_links")


class MedicineCategory(Base):
    __tablename__ = "MEDICINE_CATEGORIES"

    category_id: Mapped[int] = mapped_column("CATEGORY_ID", Integer, primary_key=True, autoincrement=True)
    category_name: Mapped[str] = mapped_column("CATEGORY_NAME", String(100), nullable=False)
    category_key: Mapped[str] = mapped_column("CATEGORY_KEY", String(100), unique=True, nullable=False)

    medicine_links: Mapped[list["MedicineCategoryLink"]] = relationship(
        "MedicineCategoryLink",
        back_populates="category",
        cascade="all, delete-orphan",
    )


class MedicineCategoryLink(Base):
    __tablename__ = "MEDICINE_CATEGORY_MAP"

    medicine_id: Mapped[int] = mapped_column(
        "MEDICINE_ID",
        Integer,
        ForeignKey("MEDICINES.MEDICINE_ID", ondelete="CASCADE"),
        primary_key=True,
    )
    category_id: Mapped[int] = mapped_column(
        "CATEGORY_ID",
        Integer,
        ForeignKey("MEDICINE_CATEGORIES.CATEGORY_ID", ondelete="RESTRICT"),
        primary_key=True,
    )
    category_order: Mapped[int] = mapped_column("CATEGORY_ORDER", Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("CATEGORY_ORDER >= 1", name="chk_medicine_category_order"),
        UniqueConstraint("MEDICINE_ID", "CATEGORY_ORDER", name="uq_medicine_category_order"),
        Index("idx_medicine_category_lookup", "CATEGORY_ID", "MEDICINE_ID"),
    )

    medicine: Mapped[Medicine] = relationship("Medicine", back_populates="category_links")
    category: Mapped[MedicineCategory] = relationship("MedicineCategory", back_populates="medicine_links")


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
