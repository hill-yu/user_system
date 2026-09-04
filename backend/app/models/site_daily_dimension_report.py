from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SiteDailyDimensionReport(Base):
    __tablename__ = "site_daily_dimension_reports"
    __table_args__ = (
        UniqueConstraint(
            "site_id",
            "report_date",
            "ad_country_code",
            "ad_slot_id",
            "source_kind",
            name="uq_site_daily_dimensions_key",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("managed_accounts.id"), nullable=False, index=True)
    node_id: Mapped[int] = mapped_column(ForeignKey("managed_nodes.id"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("managed_sites.id"), nullable=False, index=True)
    report_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    ad_country_code: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    ad_country_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    ad_slot_id: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    ad_slot_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False, default="authoritative_daily")
    requests: Mapped[int] = mapped_column(nullable=False, default=0)
    responses_served: Mapped[int] = mapped_column(nullable=False, default=0)
    impressions: Mapped[int] = mapped_column(nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(nullable=False, default=0)
    revenue: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    ecpm: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    coverage_rate: Mapped[Decimal] = mapped_column(Numeric(18, 9), nullable=False, default=Decimal("0"))
    click_through_rate: Mapped[Decimal] = mapped_column(Numeric(18, 9), nullable=False, default=Decimal("0"))
    impression_rate: Mapped[Decimal] = mapped_column(Numeric(18, 9), nullable=False, default=Decimal("0"))
    coverage_hours: Mapped[int] = mapped_column(nullable=False, default=0)
    expected_hours: Mapped[int] = mapped_column(nullable=False, default=0)
    is_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
