"""Cross-market context snapshots; indicative data only, never execution quotes."""
from datetime import datetime, timezone
from .collector import fetch_chart

SYMBOLS = {
    "QQQ": {"symbol":"QQQ","label":"Nasdaq-100 ETF","role":"growth/risk appetite"},
    "VIX": {"symbol":"^VIX","label":"CBOE Volatility Index","role":"implied equity volatility"},
    "US10Y": {"symbol":"^TNX","label":"CBOE 10-Year Treasury Yield Index","role":"long-term yield proxy"},
    "DXY": {"symbol":"DX-Y.NYB","label":"US Dollar Index","role":"USD strength proxy"},
}


def _one(symbol):
    block=fetch_chart("1d",45,symbol=symbol)
    candles=block.get("candles",[])
    if block.get("status")!="ok" or len(candles)<2:
        return {"status":"unavailable","symbol":symbol,"source":block.get("source"),
                "error":block.get("errors",[])}
    latest,previous=candles[-1],candles[-2]
    change=latest["close"]-previous["close"]
    pct=change/previous["close"]*100 if previous["close"] else None
    age=datetime.now(timezone.utc).timestamp()-latest["close_time"]
    return {"status":"ok","freshness":"fresh" if -60<=age<=4*86400 else "stale",
        "symbol":symbol,"source":block.get("source"),
        "latest_completed_session":datetime.fromtimestamp(latest["close_time"],timezone.utc).isoformat(),
        "close":latest["close"],"previous_close":previous["close"],
        "change":round(change,6),"change_pct":round(pct,4) if pct is not None else None,
        "data_age_seconds":round(age),
        "interpretation_role":SYMBOLS[symbol]["role"]}


def collect_context():
    results={}
    for key,meta in SYMBOLS.items():
        results[key]={"label":meta["label"],**_one(meta["symbol"])}
    return {"schema_version":"task-b-context-v1","generated_at":datetime.now(timezone.utc).isoformat(),
        "provider":"Yahoo Finance chart (unofficial public endpoint)",
        "instruments":results,
        "breadth":{"status":"not_implemented","reason":"No validated official/free breadth feed is configured."},
        "limitations":["Daily completed bars are context only, not live quotes.",
            "QQQ, VIX, ^TNX and DXY are proxy indicators and may be delayed or unavailable.",
            "No intraday market breadth, advance/decline line, or NYSE new highs/lows are claimed."]}
