"""Read-only SPY collector using Yahoo Finance's public chart endpoint."""
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASES = ("https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com")
CHARTS = {"1M": ("1mo", 3650), "1w": ("1wk", 1825), "1d": ("1d", 730),
          "1h": ("60m", 730), "15m": ("15m", 60)}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 TaskB-SPY/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        if r.status != 200:
            raise RuntimeError(f"HTTP {r.status}")
        return json.loads(r.read().decode("utf-8"))


def fetch_chart(interval, days):
    end = int(time.time())
    params = urllib.parse.urlencode({"period1": end-days*86400, "period2": end,
        "interval": interval, "events": "div,splits", "includePrePost": "false"})
    errors = []
    for base in BASES:
        try:
            payload = _get(f"{base}/v8/finance/chart/SPY?{params}")
            rows = payload.get("chart", {}).get("result") or []
            if not rows:
                raise ValueError(str(payload.get("chart", {}).get("error") or "empty result"))
            row = rows[0]
            ts = row.get("timestamp") or []
            quote = (row.get("indicators", {}).get("quote") or [{}])[0]
            adjusted = (row.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []
            candles = []
            for i, stamp in enumerate(ts):
                vals = {k: (quote.get(k) or [None]*len(ts))[i] for k in ("open","high","low","close","volume")}
                if any(v is None for v in vals.values()):
                    continue
                candles.append({"open_time": int(stamp), "close_time": int(stamp),
                    **{k: float(v) for k,v in vals.items()},
                    "adjusted_close": float(adjusted[i]) if i < len(adjusted) and adjusted[i] is not None else None})
            if len(candles) < 2:
                raise ValueError(f"only {len(candles)} usable candles")
            meta = row.get("meta", {})
            return {"status":"ok", "interval":interval, "source":"Yahoo Finance chart",
                    "retrieved_at":datetime.now(timezone.utc).isoformat(), "exchange":meta.get("fullExchangeName") or meta.get("exchangeName"),
                    "timezone":meta.get("exchangeTimezoneName"), "currency":meta.get("currency"),
                    "price_adjustment":"unadjusted_ohlc", "candles":candles, "meta":meta, "errors":errors}
        except Exception as exc:
            errors.append({"provider":base,"error":str(exc)})
    return {"status":"unavailable","interval":interval,"source":None,
            "retrieved_at":datetime.now(timezone.utc).isoformat(),"candles":[],"errors":errors}


def collect():
    started = datetime.now(timezone.utc)
    frames = {tf: fetch_chart(interval, days) for tf,(interval,days) in CHARTS.items()}
    meta = frames.get("1d", {}).get("meta", {})
    now = datetime.now(timezone.utc)
    stamp = meta.get("regularMarketTime")
    observed = datetime.fromtimestamp(stamp, timezone.utc).isoformat() if stamp else None
    age = (now.timestamp()-stamp) if stamp else None
    price = meta.get("regularMarketPrice")
    fresh = isinstance(price,(int,float)) and price > 0 and age is not None and -60 <= age <= 300
    return {"schema_version":"task-b-market-data-v1","symbol":"SPY",
        "instrument":"SPDR S&P 500 ETF Trust","exchange":meta.get("fullExchangeName") or meta.get("exchangeName"),
        "currency":meta.get("currency"),"quote_type":meta.get("quoteType"),
        "reference_price":{"price":float(price) if fresh else None,
            "source":"Yahoo Finance regularMarketPrice" if fresh else None,
            "quote_type":"provider_regular_market_quote","observed_at":observed,
            "age_seconds":round(age) if age is not None else None,
            "status":"fresh" if fresh else "unavailable_or_stale","execution_allowed":bool(fresh)},
        "price_adjustment_policy":"Technical levels use unadjusted OHLC only; adjusted_close is metadata.",
        "timeframes":frames,"collection_started_at":started.isoformat(),
        "collection_completed_at":datetime.now(timezone.utc).isoformat()}
