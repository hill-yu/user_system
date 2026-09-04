from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ImportStagingRow(Base):
    __tablename__ = "import_staging_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    import_batch_id: Mapped[int] = mapped_column(ForeignKey("import_batches.id"), nullable=False, index=True)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    external_site_key: Mapped[str] = mapped_column(String(255), nullable=False)
    mapped_site_id: Mapped[int | None] = mapped_column(ForeignKey("managed_sites.id"), nullable=True, index=True)
    mapping_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unmatched")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    requests: Mapped[int] = mapped_column(nullable=False, default=0)
    responses_served: Mapped[int] = mapped_column(nullable=False, default=0)
    impressions: Mapped[int] = mapped_column(nullable=False, default=0)
    clicks: Mapped[int] = mapped_column(nullable=False, default=0)
    revenue: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    source_currency: Mapped[str] = mapped_column(String(10), nullable=False)
    source_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
