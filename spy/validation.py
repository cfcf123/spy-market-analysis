"""Out-of-sample walk-forward and execution-cost sensitivity checks.

Each fold uses only bars available up to that fold's end. The warm-up prefix is
provided for indicators, but entries are restricted to the test fold. No parameters
are optimized or fed back into the live decision engine.
"""
from spy.backtest import KEYS, WARMUP, _run_one

FOLD_COUNT = 4
COST_SCENARIOS_BPS = (1.0, 2.0, 5.0, 10.0)


def run_validation(candles):
    n = len(candles)
    if n < 250:
        return {"status": "insufficient_history", "candle_count": n,
                "walk_forward": [], "cost_sensitivity": {}}
    first_test = max(WARMUP + 1, int(n * 0.60))
    remaining = n - first_test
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
            result = _run_one(key, segment, start_index=local_start, cost_bps=2.0)
            strategies[key] = result["metrics"]
        folds.append({
            "fold": fold_no + 1,
            "test_start": candles[start].get("date") or candles[start].get("open_time"),
            "test_end": candles[end - 1].get("date") or candles[end - 1].get("open_time"),
            "bar_count": end - start,
            "strategies": strategies,
        })

    sensitivity = {}
    for key in KEYS:
        sensitivity[key] = {}
        for cost in COST_SCENARIOS_BPS:
            result = _run_one(key, candles, cost_bps=cost)
            sensitivity[key][str(int(cost)) + "_bps_each_side"] = result["metrics"]

    return {
        "status": "ok",
        "candle_count": n,
        "methodology": {
            "walk_forward": "expanding history; first 60% is initial development period; remaining 40% split into four chronological test folds",
            "fold_execution": "entries restricted to each test fold; preceding bars used only as indicator warm-up; trades are closed within each fold",
            "cost_sensitivity": "full-window descriptive reruns at 1, 2, 5, and 10 bps per side; not used to select parameters",
            "parameter_optimization": "none",
            "strategy_weights_changed": False,
        },
        "walk_forward": folds,
        "cost_sensitivity": sensitivity,
        "limitations": [
            "Four test folds may contain too few trades for statistical confidence; report low sample counts rather than pooling them into a false precision.",
            "Market-regime labels and dividend-adjusted total-return accounting are not yet implemented.",
            "Cost sensitivity varies assumed slippage only; commissions, spread dynamics, market impact, and borrow costs are not modeled.",
            "No parameter search was performed, so this validation does not establish an optimal parameter set.",
        ],
    }
