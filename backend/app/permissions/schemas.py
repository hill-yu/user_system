from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_validator


class AccountPermissionUpdate(BaseModel):
    account_id: int


class NodePermissionUpdate(BaseModel):
    node_id: int


class AppPackagePermissionUpdate(BaseModel):
    app_package_id: int


class SitePermissionUpdate(BaseModel):
    site_id: int
    can_view: bool = True
    settlement_ratio: Decimal = Decimal("1.0000")
    revenue_share_ratio: Decimal = Decimal("1.0000")

    @field_validator("settlement_ratio")
    @classmethod
    def validate_settlement_ratio(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("settlement_ratio must be greater than 0")
        return value

    @field_validator("revenue_share_ratio")
    @classmethod
    def validate_revenue_share_ratio(cls, value: Decimal) -> Decimal:
        if value < 0:
            raise ValueError("revenue_share_ratio must be greater than or equal to 0")
        return value


class LinkPermissionUpdate(BaseModel):
    link_id: int
    can_view: bool = True
    settlement_ratio: Decimal
    revenue_share_ratio: Decimal

    @field_validator("settlement_ratio")
    @classmethod
    def validate_settlement_ratio(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("settlement_ratio must be greater than 0")
        return value

    @field_validator("revenue_share_ratio")
    @classmethod
    def validate_revenue_share_ratio(cls, value: Decimal) -> Decimal:
        if value < 0:
            raise ValueError("revenue_share_ratio must be greater than or equal to 0")
        return value


class LinkPermissionPatchRequest(BaseModel):
    can_view: bool = True
    settlement_ratio: Decimal
    revenue_share_ratio: Decimal

    @field_validator("settlement_ratio")
    @classmethod
    def validate_settlement_ratio(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("settlement_ratio must be greater than 0")
        return value

    @field_validator("revenue_share_ratio")
    @classmethod
    def validate_revenue_share_ratio(cls, value: Decimal) -> Decimal:
        if value < 0:
            raise ValueError("revenue_share_ratio must be greater than or equal to 0")
        return value


class SitePermissionPatchRequest(BaseModel):
    can_view: bool = True
    settlement_ratio: Decimal
    revenue_share_ratio: Decimal

    @field_validator("settlement_ratio")
    @classmethod
    def validate_settlement_ratio(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("settlement_ratio must be greater than 0")
        return value

    @field_validator("revenue_share_ratio")
    @classmethod
    def validate_revenue_share_ratio(cls, value: Decimal) -> Decimal:
        if value < 0:
            raise ValueError("revenue_share_ratio must be greater than or equal to 0")
        return value


class PermissionUpdateRequest(BaseModel):
    account_permissions: list[AccountPermissionUpdate] | None = None
    node_permissions: list[NodePermissionUpdate] | None = None
    app_package_permissions: list[AppPackagePermissionUpdate] | None = None
    site_permissions: list[SitePermissionUpdate] | None = None
    link_permissions: list[LinkPermissionUpdate] | None = None


class LinkPermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    link_id: int
    can_view: bool
    settlement_ratio: Decimal
    revenue_share_ratio: Decimal
    created_by: int | None
    updated_by: int | None
    created_at: datetime
    updated_at: datetime


class SitePermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    site_id: int
    can_view: bool
    settlement_ratio: Decimal
    revenue_share_ratio: Decimal


class PermissionBundleResponse(BaseModel):
    account_permissions: list[int]
    node_permissions: list[int]
    app_package_permissions: list[int]
    site_permissions: list[int]
    site_permission_rows: list[SitePermissionResponse]
    link_permissions: list[LinkPermissionResponse]
