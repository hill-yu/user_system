from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class DailyDimensionRow(BaseModel):
    account_id: int
    account_name: str
    site_id: int | None = None
    site_name: str | None = None
    report_date: date
    ad_country_code: str
    ad_country_name: str
    ad_slot_id: str
    ad_slot_name: str
    requests: int
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    coverage_rate: Decimal
    click_through_rate: Decimal
    impression_rate: Decimal
    coverage_hours: int
    expected_hours: int
    is_complete: bool
    currency: str
    data_source: str


class DailyDimensionListResponse(BaseModel):
    items: list[DailyDimensionRow]
    page: int
    page_size: int
    total: int
    dimension_data_available: bool
    available_from: date


class HourlyDimensionRow(BaseModel):
    account_id: int
    account_name: str
    site_id: int | None = None
    site_name: str | None = None
    report_time_utc: datetime
    display_time: datetime
    report_timezone: str
    source_timezone: str
    ad_country_code: str
    ad_country_name: str
    ad_slot_id: str
    ad_slot_name: str
    requests: int
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    coverage_rate: Decimal
    click_through_rate: Decimal
    impression_rate: Decimal
    currency: str
    data_source: str


class HourlyDimensionListResponse(BaseModel):
    items: list[HourlyDimensionRow]
    page: int
    page_size: int
    total: int
    dimension_data_available: bool
    available_from: date
