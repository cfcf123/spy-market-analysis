"""Read-only SPY collector using Yahoo Finance public chart data; only completed regular-session bars."""
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from .massive import fetch_aggs, fetch_last_trade

BASES = ("https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com")
# Massive hourly custom bars limit the number of base minute aggregates; 90 calendar days
# supplies >200 RTH hourly bars while staying comfortably within the 50,000 base-bar cap.
# Yahoo rejects the exact 60-day 15m boundary in fallback mode; 59 days stays inside its limit.
CHARTS = {"1M": ("1mo", 3650), "1w": ("1wk", 1825), "1d": ("1d", 1825),
          "1h": ("60m", 90), "15m": ("15m", 59)}
ET = ZoneInfo("America/New_York")
DURATION = {"60m": 3600, "15m": 900}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 TaskB-SPY/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        if r.status != 200:
            raise RuntimeError(f"HTTP {r.status}")
        return json.loads(r.read().decode("utf-8"))


def _session_bounds(day, calendar):
    label = day.isoformat()
    try:
        row = calendar.schedule.loc[label]
        return int(row["open"].timestamp()), int(row["close"].timestamp())
    except KeyError:
        return None


def _closed_candles(raw, interval, now):
    """Drop forming bars and all bars outside the XNYS regular session."""
    import exchange_calendars as xcals
    from datetime import timedelta
    cal = xcals.get_calendar("XNYS")
    output = []
    # Weekly/monthly current bars are conservatively excluded until a later
    # period appears in the feed; previous bars are confirmed closed by next open.
    for i, row in enumerate(raw):
        stamp = int(row["open_time"])
        local_day = datetime.fromtimestamp(stamp, ET).date()
        if interval in ("1wk", "1mo"):
            if i == len(raw) - 1:
                continue
            next_open = int(raw[i + 1]["open_time"])
            close_ts = next_open - 1
            if close_ts >= int(now.timestamp()):
                continue
        else:
            bounds = _session_bounds(local_day, cal)
            if not bounds:
                continue
            session_open, session_close = bounds
            if interval == "1d":
                close_ts = session_close
                if close_ts > int(now.timestamp()):
                    continue
            else:
                duration = DURATION[interval]
                close_ts = stamp + duration
                if stamp < session_open or close_ts > session_close or close_ts > int(now.timestamp()):
                    continue
        item = dict(row)
        item["close_time"] = close_ts
        item["session"] = "regular"
        output.append(item)
    return output


def _fetch_massive_chart(interval, days, symbol="SPY"):
    """Massive is preferred for SPY intraday bars; only closed RTH candles survive."""
    block = fetch_aggs(interval, days, symbol=symbol)
    candles = _closed_candles(block.get("candles", []), interval, datetime.now(timezone.utc))
    if len(candles) < 2:
        raise ValueError(f"Massive returned only {len(candles)} completed regular-session candles")
    latest_close = candles[-1].get("close_time")
    age = datetime.now(timezone.utc).timestamp() - latest_close if latest_close else None
    # Match the validator's four-hour intraday freshness ceiling. A successful
    # HTTP response must not suppress Yahoo fallback when the actual bars are stale.
    if age is None or age < -60 or age > 14400:
        raise ValueError(
            f"Massive {interval} bars are stale (age_seconds={round(age) if age is not None else 'unknown'})"
        )
    block["candles"] = candles
    block["exchange"] = "XNYS"
    block["timezone"] = "America/New_York"
    block["currency"] = "USD"
    block["meta"] = {}
    return block

def fetch_chart(interval, days, symbol="SPY"):
    end = int(time.time())
    params = urllib.parse.urlencode({"period1": end-days*86400, "period2": end,
        "interval": interval, "events": "div,splits", "includePrePost": "false"})
    errors = []
    # Massive is preferred for SPY intraday bars when configured. Daily/weekly/
    # monthly history remains on Yahoo to preserve existing session semantics.
    import os
    if symbol == "SPY" and interval in ("15m", "60m") and os.getenv("MASSIVE_API_KEY"):
        try:
            return _fetch_massive_chart(interval, days, symbol)
        except Exception as exc:
            errors.append({"provider": "Massive Stocks REST", "error": str(exc)})
    for base in BASES:
        try:
            payload = _get(f"{base}/v8/finance/chart/{urllib.parse.quote(symbol, safe="^")}?{params}")
            rows = payload.get("chart", {}).get("result") or []
            if not rows:
                raise ValueError(str(payload.get("chart", {}).get("error") or "empty result"))
            row = rows[0]
            ts = row.get("timestamp") or []
            quote = (row.get("indicators", {}).get("quote") or [{}])[0]
            adjusted = (row.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []
            raw = []
            for i, stamp in enumerate(ts):
                vals = {k: (quote.get(k) or [None]*len(ts))[i] for k in ("open","high","low","close","volume")}
                if any(v is None for v in vals.values()):
                    continue
                raw.append({"open_time":int(stamp), **{k:float(v) for k,v in vals.items()},
                    "adjusted_close":float(adjusted[i]) if i<len(adjusted) and adjusted[i] is not None else None})
            candles = _closed_candles(raw, interval, datetime.now(timezone.utc))
            if len(candles) < 2:
                raise ValueError(f"only {len(candles)} completed regular-session candles")
            meta = row.get("meta", {})
            return {"status":"ok", "symbol":symbol, "interval":interval, "source":"Yahoo Finance chart",
                "retrieved_at":datetime.now(timezone.utc).isoformat(),
                "exchange":meta.get("fullExchangeName") or meta.get("exchangeName"),
                "timezone":meta.get("exchangeTimezoneName"), "currency":meta.get("currency"),
                "price_adjustment":"unadjusted_ohlc", "candles":candles, "meta":meta, "errors":errors}
        except Exception as exc:
            errors.append({"provider":base,"error":str(exc)})
    return {"status":"unavailable","symbol":symbol,"interval":interval,"source":None,
        "retrieved_at":datetime.now(timezone.utc).isoformat(),"candles":[],"errors":errors}


def collect():
    started = datetime.now(timezone.utc)
    frames = {tf:fetch_chart(interval,days) for tf,(interval,days) in CHARTS.items()}
    meta = frames.get("1d",{}).get("meta",{})
    now = datetime.now(timezone.utc)
    massive_trade = None
    massive_quote_error = None
    import os
    if os.getenv("MASSIVE_API_KEY"):
        try:
            massive_trade = fetch_last_trade("SPY")
        except Exception as exc:
            massive_quote_error = str(exc)
    if massive_trade:
        stamp = massive_trade["timestamp"]
        observed = massive_trade["observed_at"]
        price = massive_trade["price"]
        quote_source = massive_trade["source"]
        quote_provider_status = massive_trade.get("provider_status")
    else:
        stamp = meta.get("regularMarketTime")
        observed = datetime.fromtimestamp(stamp,timezone.utc).isoformat() if stamp else None
        price = meta.get("regularMarketPrice")
        quote_source = "Yahoo Finance regularMarketPrice"
        quote_provider_status = None
    age = now.timestamp()-stamp if stamp else None
    fresh = isinstance(price,(int,float)) and price>0 and age is not None and -60<=age<=300
    return {"schema_version":"task-b-market-data-v1","symbol":"SPY",
        "instrument":"SPDR S&P 500 ETF Trust","exchange":meta.get("fullExchangeName") or meta.get("exchangeName"),
        "currency":meta.get("currency"),"quote_type":meta.get("quoteType"),
        "reference_price":{"price":float(price) if fresh else None,
            "source":quote_source if fresh else None,
            "provider_status":quote_provider_status,"fallback_error":massive_quote_error,
            "quote_type":"provider_regular_market_quote","observed_at":observed,
            "age_seconds":round(age) if age is not None else None,
            "status":"fresh" if fresh else "unavailable_or_stale","execution_allowed":bool(fresh)},
        "price_adjustment_policy":"Technical levels use unadjusted OHLC only; adjusted_close is metadata.",
        "timeframes":frames,"collection_started_at":started.isoformat(),
        "collection_completed_at":datetime.now(timezone.utc).isoformat()}
