from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class LinkDailyReport(Base):
    __tablename__ = "link_daily_reports"
    __table_args__ = (UniqueConstraint("link_id", "report_date", name="uq_link_daily_reports_link_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("managed_accounts.id"), nullable=False, index=True)
    node_id: Mapped[int] = mapped_column(ForeignKey("managed_nodes.id"), nullable=False, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("managed_sites.id"), nullable=False, index=True)
    link_id: Mapped[int] = mapped_column(ForeignKey("managed_links.id"), nullable=False, index=True)
    report_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    responses_served: Mapped[int] = mapped_column(nullable=False, default=0)
    impressions: Mapped[int] = mapped_column(nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(nullable=False, default=0)
    revenue: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    ecpm: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    source_run_id: Mapped[int | None] = mapped_column(nullable=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
