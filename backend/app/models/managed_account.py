from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ManagedAccount(Base):
    __tablename__ = "managed_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    external_account_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    account_name: Mapped[str] = mapped_column(String(255), nullable=False)
    network_code: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    currency: Mapped[str] = mapped_column(String(10), nullable=False, server_default="USD")
    display_currency: Mapped[str] = mapped_column(String(10), nullable=False, server_default="USD")
    default_display_timezone: Mapped[str] = mapped_column("timezone", String(64), nullable=False, server_default="UTC")
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
