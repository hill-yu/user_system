from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AppPackageSiteBinding(Base):
    __tablename__ = "app_package_site_bindings"
    __table_args__ = (
        UniqueConstraint(
            "app_package_id",
            "site_id",
            "effective_start_date",
            name="uq_app_package_site_bindings_package_site_start",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    app_package_id: Mapped[int] = mapped_column(ForeignKey("app_packages.id"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("managed_sites.id"), nullable=False, index=True)
    effective_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    effective_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
