from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, field_serializer, model_validator


RATE_QUANTUM = Decimal("0.000000001")


def _rate(numerator: int, denominator: int) -> Decimal:
    if denominator <= 0:
        return Decimal("0").quantize(RATE_QUANTUM)
    return (Decimal(numerator) / Decimal(denominator)).quantize(RATE_QUANTUM)


class _DerivedRateRow(BaseModel):
    @model_validator(mode="after")
    def derive_rates(self) -> "_DerivedRateRow":
        self.match_rate = _rate(self.responses_served, self.requests)
        self.fill_rate = _rate(self.impressions, self.responses_served)
        return self

    @field_serializer("match_rate", "fill_rate", check_fields=False)
    def serialize_rate(self, value: Decimal) -> str:
        return format(value, ".9f")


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
    data_sources: list[str] = []
    import_batch_ids: list[int] = []


class AccountDailyReportRow(_DerivedRateRow):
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
    match_rate: Decimal = Decimal("0.000000000")
    fill_rate: Decimal = Decimal("0.000000000")
    share_revenue: Decimal
    currency: str = "USD"
    data_source: str | None = None
    import_batch_id: int | None = None
    data_sources: list[str] = []
    import_batch_ids: list[int] = []


class SiteDailyReportRow(_DerivedRateRow):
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
    match_rate: Decimal = Decimal("0.000000000")
    fill_rate: Decimal = Decimal("0.000000000")
    share_revenue: Decimal
    currency: str = "USD"
    data_source: str | None = None
    import_batch_id: int | None = None
    data_sources: list[str] = []
    import_batch_ids: list[int] = []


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
    data_source: str | None = None
    import_batch_id: int | None = None
    data_sources: list[str] = []
    import_batch_ids: list[int] = []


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


class PublicAccountDailyReportRow(AccountDailyReportRow):
    data_source: str | None = Field(default=None, exclude=True)
    import_batch_id: int | None = Field(default=None, exclude=True)
    data_sources: list[str] = Field(default_factory=list, exclude=True)
    import_batch_ids: list[int] = Field(default_factory=list, exclude=True)


class PublicAccountDailyReportListResponse(AccountDailyReportListResponse):
    items: list[PublicAccountDailyReportRow]


class PublicSiteDailyReportRow(SiteDailyReportRow):
    data_source: str | None = Field(default=None, exclude=True)
    import_batch_id: int | None = Field(default=None, exclude=True)
    data_sources: list[str] = Field(default_factory=list, exclude=True)
    import_batch_ids: list[int] = Field(default_factory=list, exclude=True)


class PublicSiteDailyReportListResponse(BaseModel):
    items: list[PublicSiteDailyReportRow]
    timezone: str = "UTC"


class PublicAppPackageDailyReportRow(AppPackageDailyReportRow):
    data_source: str | None = Field(default=None, exclude=True)
    import_batch_id: int | None = Field(default=None, exclude=True)
    data_sources: list[str] = Field(default_factory=list, exclude=True)
    import_batch_ids: list[int] = Field(default_factory=list, exclude=True)


class PublicAppPackageDailyReportListResponse(BaseModel):
    items: list[PublicAppPackageDailyReportRow]
    timezone: str = "UTC"


class PublicOverviewReportResponse(OverviewReportRow):
    data_sources: list[str] = Field(default_factory=list, exclude=True)
    import_batch_ids: list[int] = Field(default_factory=list, exclude=True)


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
