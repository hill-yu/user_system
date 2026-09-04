from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, field_validator


class AppPackageCreateRequest(BaseModel):
    package_name: str
    package_code: str
    status: str = "active"
    is_active: bool = True
    notes: str | None = None

    @field_validator("package_name", "package_code")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("value must not be blank")
        return normalized


class AppPackageUpdateRequest(AppPackageCreateRequest):
    pass


class AppPackageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    package_name: str
    package_code: str
    status: str
    is_active: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime


class AppPackageListResponse(BaseModel):
    items: list[AppPackageRead]


class AppPackageSiteBindingCreateRequest(BaseModel):
    site_id: int
    effective_start_date: date
    effective_end_date: date | None = None
    status: str = "active"

    @field_validator("effective_end_date")
    @classmethod
    def validate_date_range(cls, value: date | None, info) -> date | None:
        start_date = info.data.get("effective_start_date")
        if value is not None and start_date is not None and value < start_date:
            raise ValueError("effective_end_date must be greater than or equal to effective_start_date")
        return value


class AppPackageSiteBindingUpdateRequest(BaseModel):
    effective_start_date: date
    effective_end_date: date | None = None
    status: str = "active"

    @field_validator("effective_end_date")
    @classmethod
    def validate_date_range(cls, value: date | None, info) -> date | None:
        start_date = info.data.get("effective_start_date")
        if value is not None and start_date is not None and value < start_date:
            raise ValueError("effective_end_date must be greater than or equal to effective_start_date")
        return value


class AppPackageSiteBindingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    app_package_id: int
    site_id: int
    effective_start_date: date
    effective_end_date: date | None
    status: str
    created_at: datetime
    updated_at: datetime


class AppPackageSiteBindingListResponse(BaseModel):
    items: list[AppPackageSiteBindingRead]
