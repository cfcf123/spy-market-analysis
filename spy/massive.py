"""Minimal Massive Stocks REST adapter.

Uses only stdlib HTTP; never logs or returns the API key. Intraday aggregates
are requested unadjusted. Entitlement/delay status is preserved for auditing.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE_URL = "https://api.massive.com"


class MassiveAPIError(RuntimeError):
    pass


def _request_json(path, params=None, api_key=None):
    key = api_key or os.getenv("MASSIVE_API_KEY")
    if not key:
        raise MassiveAPIError("MASSIVE_API_KEY is not configured")
    if str(path).startswith("https://"):
        parsed = urllib.parse.urlsplit(str(path))
        if parsed.scheme != "https" or parsed.netloc != "api.massive.com":
            raise MassiveAPIError("Massive pagination URL rejected: unexpected host")
        if params:
            raise MassiveAPIError("Massive pagination URL cannot accept extra parameters")
        url = str(path)
    else:
        query = urllib.parse.urlencode(params or {})
        url = f"{BASE_URL}{path}" + (f"?{query}" if query else "")
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {key}", "Accept": "application/json",
                 "User-Agent": "TaskB-SPY/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status != 200:
                raise MassiveAPIError(f"Massive HTTP {response.status}")
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Do not include request URL/headers: they may contain credentials in future changes.
        raise MassiveAPIError(f"Massive HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise MassiveAPIError(f"Massive request failed: {type(exc).__name__}") from None


def _timestamp_seconds(value):
    stamp = float(value)
    if stamp > 1e17:   # nanoseconds
        return int(stamp / 1_000_000_000)
    if stamp > 1e11:   # milliseconds
        return int(stamp / 1_000)
    return int(stamp)


def fetch_aggs(interval, days, symbol="SPY", api_key=None, now=None):
    """Fetch unadjusted 15m or 1h aggregates; returns normalized raw candles."""
    mapping = {"15m": (15, "minute"), "60m": (1, "hour")}
    if interval not in mapping:
        raise ValueError(f"Unsupported Massive interval: {interval}")
    multiplier, timespan = mapping[interval]
    current = now or datetime.now(timezone.utc)
    end_date = current.date()
    start_date = (current - timedelta(days=int(days))).date()
    path = (f"/v2/aggs/ticker/{urllib.parse.quote(symbol, safe='')}/range/"
            f"{multiplier}/{timespan}/{start_date.isoformat()}/{end_date.isoformat()}")
    payload = _request_json(path, {"adjusted": "false", "sort": "asc", "limit": 50000}, api_key)
    statuses = []
    pages = 0
    rows = []
    # Massive paginates large aggregate responses with next_url. Follow only
    # the documented API host and fail closed rather than silently truncating.
    while True:
        status = str(payload.get("status", "")).upper()
        if status not in ("OK", "DELAYED"):
            raise MassiveAPIError(f"Massive aggregates status: {status or 'missing'}")
        statuses.append(status)
        rows.extend(payload.get("results") or [])
        pages += 1
        next_url = payload.get("next_url")
        if not next_url:
            break
        if pages >= 20:
            raise MassiveAPIError("Massive aggregates exceeded 20 pagination pages")
        payload = _request_json(next_url, api_key=api_key)
    status = "DELAYED" if "DELAYED" in statuses else "OK"
    candles = []
    seen = set()
    for row in rows:
        if row.get("t") in seen:
            continue
        seen.add(row.get("t"))
        required = ("o", "h", "l", "c", "v", "t")
        if any(row.get(key) is None for key in required):
            continue
        candles.append({
            "open_time": _timestamp_seconds(row["t"]),
            "open": float(row["o"]), "high": float(row["h"]),
            "low": float(row["l"]), "close": float(row["c"]),
            "volume": float(row["v"]),
            "vwap": float(row["vw"]) if row.get("vw") is not None else None,
            "transactions": int(row["n"]) if row.get("n") is not None else None,
        })
    if not candles:
        raise MassiveAPIError("Massive returned no usable aggregate bars")
    return {
        "status": "ok", "provider_status": status, "symbol": symbol,
        "interval": interval, "source": "Massive Stocks REST aggregates",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "price_adjustment": "unadjusted_ohlc", "candles": candles,
        "results_count": len(candles), "pagination_pages": pages, "errors": [],
    }


def fetch_last_trade(symbol="SPY", api_key=None):
    """Fetch last trade when the account entitlement permits; otherwise caller falls back."""
    path = f"/v2/last/trade/{urllib.parse.quote(symbol, safe='')}"
    payload = _request_json(path, api_key=api_key)
    result = payload.get("results") or payload.get("result") or {}
    price = result.get("p", result.get("price"))
    stamp = result.get("t", result.get("timestamp"))
    if price is None or stamp is None:
        raise MassiveAPIError("Massive last-trade response lacks price/timestamp")
    return {
        "price": float(price),
        "observed_at": datetime.fromtimestamp(_timestamp_seconds(stamp), timezone.utc).isoformat(),
        "timestamp": _timestamp_seconds(stamp),
        "source": "Massive Stocks REST last trade",
        "provider_status": str(payload.get("status", "unknown")).upper(),
    }
