"""Exchange rates — USD base. Hardcoded defaults + optional live refresh from ECB via Frankfurter API.

Manual update: POST /api/v1/resources/exchange-rates/refresh
View current:   GET  /api/v1/resources/exchange-rates
"""

import logging
from decimal import Decimal

import httpx

logger = logging.getLogger(__name__)

# ── Hardcoded defaults (fallback if refresh fails) ──────────
_DEFAULT_RATES: dict[str, dict] = {
    "USD": {"name": "US Dollar",        "symbol": "$",   "rate": Decimal("1.0")},
    "CNY": {"name": "Chinese Yuan",     "symbol": "¥",   "rate": Decimal("6.7738")},
    "HKD": {"name": "Hong Kong Dollar", "symbol": "HK$", "rate": Decimal("7.845")},
    "GBP": {"name": "British Pound",    "symbol": "£",   "rate": Decimal("0.74729")},
    "IDR": {"name": "Indonesian Rupiah","symbol": "Rp",  "rate": Decimal("17966")},
    "EUR": {"name": "Euro",             "symbol": "€",   "rate": Decimal("0.86583")},
    "DEM": {"name": "German Mark",      "symbol": "DM",  "rate": Decimal("1.6935")},
}

# ── Runtime rates (starts as defaults, updated by refresh) ─
_current_rates: dict[str, dict] = {k: dict(v) for k, v in _DEFAULT_RATES.items()}
_last_refresh: str | None = None

FRANKFURTER_URL = "https://api.frankfurter.dev/v2/rates?base=USD"


def get_rate(currency_code: str) -> Decimal:
    """Get current exchange rate. Falls back to 1.0 (USD)."""
    c = _current_rates.get(currency_code.upper())
    return c["rate"] if c else Decimal("1.0")


def convert_from_usd(value: Decimal, currency_code: str) -> Decimal:
    """Convert USD amount to target currency."""
    if currency_code.upper() == "USD":
        return value
    rate = get_rate(currency_code)
    return (value * rate).quantize(Decimal("0.000001"))


def convert_currency(value: Decimal, source_currency: str, target_currency: str) -> Decimal:
    """Convert an amount between supported currencies via the USD base rate table."""
    source = source_currency.upper()
    target = target_currency.upper()
    if source == target:
        return value.quantize(Decimal("0.000001"))

    source_rate = get_rate(source)
    target_rate = get_rate(target)
    value_in_usd = value if source == "USD" else value / source_rate
    if target == "USD":
        return value_in_usd.quantize(Decimal("0.000001"))
    return (value_in_usd * target_rate).quantize(Decimal("0.000001"))


def list_currencies() -> list[dict]:
    """All supported currencies with current rates."""
    return [
        {"code": code, "name": info["name"], "symbol": info["symbol"]}
        for code, info in _current_rates.items()
    ]


def get_all_rates() -> dict:
    """Return all rates with metadata (for admin view)."""
    return {
        "base": "USD",
        "last_refresh": _last_refresh,
        "rates": {
            code: {"name": info["name"], "symbol": info["symbol"], "rate": str(info["rate"])}
            for code, info in _current_rates.items()
        },
    }


async def refresh_from_api() -> dict:
    """Fetch latest rates from Frankfurter (ECB data). Updates in-memory rates.
    
    Frankfurter v2 returns: [{"date":"...","base":"USD","quote":"CNY","rate":6.78}, ...]
    
    Returns: {"status": "ok", "updated": N, "source": "ECB via Frankfurter"}
    """
    global _current_rates, _last_refresh
    from datetime import datetime, timezone

    updated = 0
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(FRANKFURTER_URL)
            resp.raise_for_status()
            data = resp.json()

        # v2 API returns a list of {date, base, quote, rate}
        if not isinstance(data, list):
            raise ValueError(f"Unexpected API response format: {type(data)}")

        # Build a lookup: quote -> rate
        api_rates: dict[str, float] = {}
        for item in data:
            if item.get("base") == "USD":
                api_rates[item["quote"]] = item["rate"]

        for code in list(_current_rates.keys()):
            if code == "USD":
                continue
            if code == "DEM":
                # DEM = EUR * 1.95583 (fixed conversion, EUR replaced DEM in 1999)
                if "EUR" in api_rates:
                    _current_rates["DEM"]["rate"] = (
                        Decimal(str(api_rates["EUR"])) * Decimal("1.95583")
                    )
                    updated += 1
            elif code in api_rates:
                _current_rates[code]["rate"] = Decimal(str(api_rates[code]))
                updated += 1

        _last_refresh = datetime.now(timezone.utc).isoformat()
        logger.info("Exchange rates refreshed: %d updated from ECB", updated)
        return {"status": "ok", "updated": updated, "source": "ECB via Frankfurter"}

    except Exception as exc:
        logger.warning("Failed to refresh rates from API, keeping current: %s", exc)
        return {"status": "error", "detail": str(exc), "updated": 0}
