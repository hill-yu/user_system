from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class OverviewReportRow(BaseModel):
    account_count: int
    site_count: int
    link_count: int
    requests: int
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    share_revenue: Decimal
    currency: str = "USD"
    timezone: str = "UTC"


class AccountDailyReportRow(BaseModel):
    account_id: int
    external_account_key: str
    account_name: str
    report_date: date
    requests: int
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    share_revenue: Decimal
    currency: str = "USD"


class SiteDailyReportRow(BaseModel):
    account_id: int
    node_id: int
    site_id: int
    external_account_key: str
    node_account_key: str
    site_name: str
    report_date: date
    requests: int
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    share_revenue: Decimal
    currency: str = "USD"


class AppPackageDailyReportRow(BaseModel):
    app_package_id: int
    app_package_name: str
    app_package_code: str
    report_date: date
    site_count: int
    requests: int
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    share_revenue: Decimal
    currency: str = "USD"


class LinkDailyReportRow(BaseModel):
    account_id: int
    node_id: int
    site_id: int
    link_id: int
    external_account_key: str
    node_account_key: str
    site_name: str
    link_key: str
    link_name: str
    report_date: date
    responses_served: int
    impressions: int
    clicks: int
    revenue: Decimal
    ecpm: Decimal
    share_revenue: Decimal
    currency: str = "USD"


class AccountDailyReportListResponse(BaseModel):
    items: list[AccountDailyReportRow]
    timezone: str = "UTC"


class SiteDailyReportListResponse(BaseModel):
    items: list[SiteDailyReportRow]
    timezone: str = "UTC"


class AppPackageDailyReportListResponse(BaseModel):
    items: list[AppPackageDailyReportRow]
    timezone: str = "UTC"


class LinkDailyReportListResponse(BaseModel):
    items: list[LinkDailyReportRow]


class OverviewReportResponse(OverviewReportRow):
    pass
