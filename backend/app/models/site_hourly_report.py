from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SiteHourlyReport(Base):
    __tablename__ = "site_hourly_reports"
    __table_args__ = (
        UniqueConstraint(
            "site_id",
            "report_time_utc",
            "ad_country_code",
            "ad_slot_id",
            name="uq_site_hourly_reports_site_time_country_slot",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("managed_accounts.id"), nullable=False, index=True)
    node_id: Mapped[int] = mapped_column(ForeignKey("managed_nodes.id"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("managed_sites.id"), nullable=False, index=True)
    report_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    source_timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    ad_country_code: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    ad_country_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    ad_slot_id: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    ad_slot_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    requests: Mapped[int] = mapped_column(nullable=False, default=0)
    responses_served: Mapped[int] = mapped_column(nullable=False, default=0)
    impressions: Mapped[int] = mapped_column(nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(nullable=False, default=0)
    revenue: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    ecpm: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    source_run_id: Mapped[int | None] = mapped_column(nullable=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
