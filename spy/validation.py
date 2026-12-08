"""Walk-forward, market-regime and execution-cost validation.

Regime labels use only trailing information available at the signal close.
No parameters are optimized and no validation result changes strategy weights.
"""
from datetime import datetime, timezone
from math import sqrt
from statistics import pstdev
from spy.backtest import KEYS, WARMUP, _run_one, _summarize

FOLD_COUNT = 4
COST_SCENARIOS_BPS = (1.0, 2.0, 5.0, 10.0)
REGIMES = ("bull", "bear", "sideways", "high_volatility")


def _date_from_timestamp(value):
    return datetime.fromtimestamp(value, timezone.utc).date().isoformat()


def _regime_by_date(candles):
    """Classify each close with trailing SMA50/SMA200 and trailing 20d realized vol."""
    closes = [float(c["close"]) for c in candles]
    labels = {}
    for i, candle in enumerate(candles):
        if i < 199:
            continue
        sma50 = sum(closes[i-49:i+1]) / 50
        sma200 = sum(closes[i-199:i+1]) / 200
        returns = []
        for j in range(i-19, i+1):
            previous = closes[j-1]
            if previous > 0:
                returns.append(closes[j] / previous - 1)
        vol = pstdev(returns) * sqrt(252) if len(returns) > 1 else 0.0
        if vol >= 0.25:
            regime = "high_volatility"
        elif closes[i] > sma200 and sma50 > sma200:
            regime = "bull"
        elif closes[i] < sma200 and sma50 < sma200:
            regime = "bear"
        else:
            regime = "sideways"
        labels[_date_from_timestamp(candle["close_time"])] = regime
    return labels


def _regime_metrics(trades, labels):
    grouped = {name: [] for name in REGIMES}
    unclassified = []
    for trade in trades:
        regime = labels.get(trade["signal_date"])
        if regime in grouped:
            grouped[regime].append(trade)
        else:
            unclassified.append(trade)
    result = {name: _summarize(items) for name, items in grouped.items()}
    result["unclassified"] = _summarize(unclassified)
    return result


def run_validation(candles):
    n = len(candles)
    if n < 250:
        return {"status": "insufficient_history", "candle_count": n,
                "walk_forward": [], "cost_sensitivity": {}, "regime_analysis": {}}
    stamps = [x["open_time"] for x in candles]
    if stamps != sorted(stamps) or len(stamps) != len(set(stamps)):
        raise ValueError("Validation candles must be unique and chronological")

    first_test = max(WARMUP + 1, int(n * 0.60))
    remaining = n - first_test
    labels = _regime_by_date(candles)
    folds = []
    for fold_no in range(FOLD_COUNT):
        start = first_test + (remaining * fold_no) // FOLD_COUNT
        end = first_test + (remaining * (fold_no + 1)) // FOLD_COUNT
        if end <= start:
            continue
        context_start = max(0, start - WARMUP)
        segment = candles[context_start:end]
        local_start = start - context_start
        strategies = {}
        for key in KEYS:
            result = _run_one(key, segment, start_index=local_start,
                              cost_bps=2.0, include_trades=True)
            strategies[key] = {
                "metrics": result["metrics"],
                "regimes": _regime_metrics(result["trades"], labels),
            }
        folds.append({
            "fold": fold_no + 1,
            "test_start": _date_from_timestamp(candles[start]["open_time"]),
            "test_end": _date_from_timestamp(candles[end - 1]["close_time"]),
            "bar_count": end - start,
            "strategies": strategies,
        })

    regime_analysis = {}
    for key in KEYS:
        result = _run_one(key, candles, cost_bps=2.0, include_trades=True)
        regime_analysis[key] = _regime_metrics(result["trades"], labels)

    sensitivity = {}
    for key in KEYS:
        sensitivity[key] = {}
        for cost in COST_SCENARIOS_BPS:
            result = _run_one(key, candles, cost_bps=cost)
            sensitivity[key][str(int(cost)) + "_bps_each_side"] = result["metrics"]

    return {
        "status": "ok",
        "candle_count": n,
        "regime_coverage": {
            "classified_signal_dates": len(labels),
            "regime_definition": "trailing 20-session annualized realized volatility >=25% takes precedence; otherwise bull if close>SMA200 and SMA50>SMA200, bear if close<SMA200 and SMA50<SMA200, else sideways",
            "lookahead": False,
        },
        "methodology": {
            "walk_forward": "expanding history; first 60% is initial development period; remaining 40% split into four chronological test folds",
            "fold_execution": "entries restricted to each test fold; preceding bars used only as indicator warm-up; trades are closed within each fold",
            "cost_sensitivity": "full-window descriptive reruns at 1, 2, 5, and 10 bps per side; not used to select parameters",
            "regime_analysis": "descriptive full-sample grouping by regime at signal close; labels use trailing data only and are not a separate untouched holdout",
            "parameter_optimization": "none",
            "strategy_weights_changed": False,
        },
        "walk_forward": folds,
        "regime_analysis": regime_analysis,
        "cost_sensitivity": sensitivity,
        "limitations": [
            "Four test folds and regime buckets may contain too few trades for statistical confidence; inspect counts before interpreting expectancy.",
            "Regime buckets are descriptive full-sample diagnostics, not an independent out-of-sample proof.",
            "Dividend-adjusted total-return accounting is not implemented.",
            "Cost sensitivity varies assumed slippage only; commissions, spread dynamics, market impact, and borrow costs are not modeled.",
            "No parameter search was performed, so this validation does not establish an optimal parameter set.",
        ],
    }
