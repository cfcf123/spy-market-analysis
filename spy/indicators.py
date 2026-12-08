"""Dependency-free indicators calculated only from supplied closed candles."""
import math


def ema(values, period):
    if len(values) < period:
        return None
    alpha = 2.0 / (period + 1)
    value = sum(values[:period]) / period
    for x in values[period:]:
        value = alpha * x + (1 - alpha) * value
    return value


def rsi(values, period=14):
    if len(values) <= period:
        return None
    changes = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = [max(x, 0.0) for x in changes[:period]]
    losses = [max(-x, 0.0) for x in changes[:period]]
    ag, al = sum(gains)/period, sum(losses)/period
    for x in changes[period:]:
        ag = (ag*(period-1) + max(x, 0.0))/period
        al = (al*(period-1) + max(-x, 0.0))/period
    return 100.0 if al == 0 else 100 - 100/(1 + ag/al)


def atr(candles, period=14):
    if len(candles) <= period:
        return None
    tr = []
    for prev, cur in zip(candles, candles[1:]):
        h, l, pc = float(cur["high"]), float(cur["low"]), float(prev["close"])
        tr.append(max(h-l, abs(h-pc), abs(l-pc)))
    value = sum(tr[:period])/period
    for x in tr[period:]:
        value = (value*(period-1) + x)/period
    return value


def calculate(candles):
    if len(candles) < 30:
        return {"status": "insufficient_history", "count": len(candles)}
    closes = [float(x["close"]) for x in candles]
    if not all(math.isfinite(x) for x in closes):
        return {"status": "invalid_values"}
    e12, e20, e26, e50, e200 = (ema(closes, n) for n in (12, 20, 26, 50, 200))
    macd_hist = []
    for i in range(26, len(closes)+1):
        a, b = ema(closes[:i], 12), ema(closes[:i], 26)
        if a is not None and b is not None:
            macd_hist.append(a-b)
    macd = e12-e26 if e12 is not None and e26 is not None else None
    signal = ema(macd_hist, 9) if len(macd_hist) >= 9 else None
    recent = candles[-20:]
    return {"status": "ok", "ema20": e20, "ema50": e50, "ema200": e200,
            "rsi14": rsi(closes), "macd": macd, "macd_signal9": signal,
            "atr14": atr(candles), "swing_high_20": max(float(x["high"]) for x in recent),
            "swing_low_20": min(float(x["low"]) for x in recent),
            "last_close": closes[-1], "candle_count": len(candles)}
