from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class SyncRunRequest(BaseModel):
    sync_mode: Literal["single_day", "date_range", "full"]
    start_date: date
    end_date: date
    sync_resources: bool = True
    sync_reports: bool = True
    node_ids: list[int] | None = None
    report_scope: Literal["hourly"] = "hourly"


class AuthoritativeDailyRunRequest(BaseModel):
    node_id: int
    report_date: date
    skip_existing: bool = False


class AuthoritativeDailyRunResponse(BaseModel):
    status: str
    reason: str | None = None
    job_id: int | None = None


class SyncJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    triggered_by_user_id: int
    sync_type: str
    start_date: date | None
    end_date: date | None
    status: str
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class SyncJobItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_type: str
    resource_date: date | None
    status: str
    error_message: str | None
    created_at: datetime


class SyncJobListResponse(BaseModel):
    items: list[SyncJobResponse]


class SyncJobDetailResponse(SyncJobResponse):
    items: list[SyncJobItemResponse]
