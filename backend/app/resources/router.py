from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.app_packages import schemas as app_package_schemas
from app.database import get_db
from app.models.managed_account import ManagedAccount
from app.models.user import User

from . import service


router = APIRouter(prefix="/api/v1/resources", tags=["resources"])


class ManagedAccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    external_account_key: str
    account_name: str
    network_code: str | None
    status: str
    currency: str
    display_currency: str
    default_display_timezone: str
    created_at: datetime
    updated_at: datetime


class AccountCurrencyUpdateRequest(BaseModel):
    currency: str | None = None
    display_currency: str | None = None


class ManagedNodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    node_name: str
    report_base_url: str
    node_account_key: str
    status: str
    created_at: datetime
    updated_at: datetime


class ManagedSiteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    node_id: int
    site_name: str
    status: str
    current_app_package_id: int | None = None
    current_app_package_name: str | None = None
    created_at: datetime
    updated_at: datetime


class ManagedLinkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    node_id: int
    site_id: int
    link_key: str
    link_name: str
    destination_url: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class ResourceBundleResponse(BaseModel):
    accounts: list[ManagedAccountRead]
    nodes: list[ManagedNodeRead]
    sites: list[ManagedSiteRead]
    links: list[ManagedLinkRead]
    app_packages: list[app_package_schemas.AppPackageRead]


@router.get("", response_model=ResourceBundleResponse)
def list_resources(
    current_user: User = Depends(require_roles("super_user", "admin", "viewer")),
    db: Session = Depends(get_db),
) -> ResourceBundleResponse:
    sites = service.list_sites_for_user(db, user=current_user)
    current_package_map = service.get_current_app_package_by_site_id(db)
    return ResourceBundleResponse(
        accounts=service.list_accounts_for_user(db, user=current_user),
        nodes=service.list_nodes_for_user(db, user=current_user),
        sites=[
            ManagedSiteRead(
                id=site.id,
                account_id=site.account_id,
                node_id=site.node_id,
                site_name=site.site_name,
                status=site.status,
                current_app_package_id=current_package_map.get(site.id).id if current_package_map.get(site.id) else None,
                current_app_package_name=current_package_map.get(site.id).package_name
                if current_package_map.get(site.id)
                else None,
                created_at=site.created_at,
                updated_at=site.updated_at,
            )
            for site in sites
        ],
        links=service.list_links_for_user(db, user=current_user),
        app_packages=service.list_app_packages_for_resource_user(db, user=current_user),
    )



class CurrencyInfo(BaseModel):
    code: str
    name: str
    symbol: str



class ExchangeRatesResponse(BaseModel):
    base: str
    last_refresh: str | None
    rates: dict


class RefreshResult(BaseModel):
    status: str
    updated: int
    source: str = ""
    detail: str = ""


@router.get("/exchange-rates", response_model=ExchangeRatesResponse)
def get_exchange_rates() -> ExchangeRatesResponse:
    from app.exchange_rates import get_all_rates

    return ExchangeRatesResponse(**get_all_rates())


@router.post("/exchange-rates/refresh", response_model=RefreshResult)
async def refresh_exchange_rates() -> RefreshResult:
    from app.exchange_rates import refresh_from_api

    result = await refresh_from_api()
    return RefreshResult(**result)


@router.get("/currencies", response_model=list[CurrencyInfo])
def list_currencies() -> list[CurrencyInfo]:
    from app.exchange_rates import list_currencies as _list

    return [CurrencyInfo(**c) for c in _list()]


@router.patch("/accounts/{account_id}/currency", response_model=ManagedAccountRead)
def update_account_currency(
    account_id: int,
    payload: AccountCurrencyUpdateRequest,
    current_user: User = Depends(require_roles("super_user")),
    db: Session = Depends(get_db),
) -> ManagedAccountRead:
    account = db.query(ManagedAccount).filter(ManagedAccount.id == account_id).first()
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="account not found")
    if payload.currency is not None:
        account.currency = payload.currency.upper()
    if payload.display_currency is not None:
        account.display_currency = payload.display_currency.upper()
    db.add(account)
    db.commit()
    db.refresh(account)
    return ManagedAccountRead.model_validate(account)
