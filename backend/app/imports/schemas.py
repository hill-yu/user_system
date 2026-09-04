from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ImportSiteRowInput(BaseModel):
    external_site_key: str = Field(min_length=1, max_length=255)
    report_date: date
    requests: int = Field(default=0, ge=0)
    responses_served: int = Field(default=0, ge=0)
    impressions: int = Field(default=0, ge=0)
    clicks: int = Field(default=0, ge=0)
    revenue: Decimal = Field(default=Decimal("0"), ge=0)
    source_currency: str = Field(min_length=1, max_length=10)
    source_timezone: str = Field(min_length=1, max_length=64)
    account_id: int | None = None


class ImportPreviewRequest(BaseModel):
    source_type: str = Field(pattern="^(manual|external_api)$")
    source_key: str = Field(min_length=1, max_length=64)
    rows: list[ImportSiteRowInput] = Field(min_length=1)
    mappings: dict[str, int] = Field(default_factory=dict)


class NowmobiPullRequest(BaseModel):
    start_date: date
    end_date: date


class TagAdPullRequest(BaseModel):
    start_date: date
    end_date: date


class ImportStagingRowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    external_site_key: str
    mapped_site_id: int | None
    mapping_status: str
    report_date: date
    revenue: Decimal


class ImportBatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source_type: str
    source_key: str
    status: str
    created_at: datetime
    confirmed_at: datetime | None


class ImportPreviewResponse(BaseModel):
    batch: ImportBatchRead
    rows: list[ImportStagingRowRead]


class NowmobiPullResponse(BaseModel):
    items: list[ImportPreviewResponse]


class TagAdPullResponse(BaseModel):
    items: list[ImportPreviewResponse]


class TagAdAutoSyncResponse(BaseModel):
    status: str
    report_date: date
    batch_id: int
    row_count: int


class DataManagerBackfillRequest(BaseModel):
    start_date: date
    end_date: date


class DataManagerSyncResponse(BaseModel):
    status: str
    report_date: date
    batch_id: int
    row_count: int


class DataManagerBackfillResponse(BaseModel):
    items: list[DataManagerSyncResponse]


class ImportBatchListResponse(BaseModel):
    items: list[ImportBatchRead]
