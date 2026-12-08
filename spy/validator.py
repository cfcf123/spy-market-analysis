"""SPY-specific validation; market holidays are not collection failures."""
from datetime import datetime, timezone
from .calendar import session_state
from .indicators import calculate

MINIMUM = {"1M":24,"1w":52,"1d":200,"1h":80,"15m":40}


def validate(data):
    now = datetime.now(timezone.utc)
    session = session_state(now)
    if data.get("symbol") != "SPY":
        raise ValueError("Task B accepts SPY only")
    quote = data.get("reference_price", {})
    warnings = []
    if quote.get("status") != "fresh":
        warnings.append("Live quote unavailable/stale; immediate execution disabled.")
    if not session["is_regular"]:
        warnings.append(f"Outside regular session ({session['state']}); observation only.")
    frames = {}
    for tf, block in data.get("timeframes", {}).items():
        candles = block.get("candles", [])
        enough = block.get("status") == "ok" and len(candles) >= MINIMUM.get(tf, 2)
        fresh, age = False, None
        if enough:
            stamps = [c["open_time"] for c in candles]
            if stamps != sorted(stamps) or len(stamps) != len(set(stamps)):
                raise ValueError(f"{tf}: candles not chronological/unique")
            for c in candles:
                vals = [c.get(k) for k in ("open","high","low","close","volume")]
                if any(not isinstance(v,(int,float)) for v in vals):
                    raise ValueError(f"{tf}: invalid OHLCV")
                o,h,l,cl,v = map(float, vals)
                if v < 0 or h < max(o,cl,l) or l > min(o,cl,h):
                    raise ValueError(f"{tf}: invalid OHLCV relationship")
                close_time = c.get("close_time")
                if not isinstance(close_time,(int,float)) or close_time >= now.timestamp():
                    raise ValueError(f"{tf}: forming/future candle was supplied")
            age = now.timestamp()-candles[-1]["close_time"]
            limit = 172800 if tf in ("1M","1w","1d") else 14400
            fresh = -60 <= age <= limit
        metrics = calculate(candles) if enough else {"status":"unavailable"}
        frames[tf] = {"status":"usable" if enough and fresh else "unavailable",
            "count":len(candles),"age_seconds":round(age) if age is not None else None,
            "latest_candle_close_utc":datetime.fromtimestamp(candles[-1]["close_time"],timezone.utc).isoformat() if candles else None,
            "source":block.get("source"),"retrieved_at":block.get("retrieved_at"),
            "price_adjustment":block.get("price_adjustment","unadjusted_ohlc"),"indicators":metrics}
        if not enough or not fresh:
            warnings.append(f"{tf}: insufficient or stale closed candles")
    return {"schema_version":"task-b-quality-v1","generated_at":now.isoformat(),
        "overall":"warning" if warnings else "ok","session":session,"warnings":warnings,
        "symbols":{"SPY":{"reference_price":quote,"timeframes":frames}}
}
