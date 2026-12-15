from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RegionalAdminScope(Base):
    __tablename__ = "REGIONAL_ADMIN_SCOPES"

    user_id: Mapped[int] = mapped_column(
        "USER_ID",
        Integer,
        ForeignKey("USERS.USER_ID", ondelete="CASCADE"),
        primary_key=True,
    )
    city: Mapped[str] = mapped_column("CITY", String(100), nullable=False)
    state: Mapped[str] = mapped_column("STATE", String(100), nullable=False)
    created_by_user_id: Mapped[int] = mapped_column(
        "CREATED_BY_USER_ID",
        Integer,
        ForeignKey("USERS.USER_ID"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        "CREATED_AT",
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
