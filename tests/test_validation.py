import unittest
from spy.validation import run_validation, _regime_by_date
from spy.report import render


class ValidationTests(unittest.TestCase):
    def _candles(self, count=420):
        candles = []
        price = 100.0
        for i in range(count):
            op = price
            close = price + (0.25 if (i // 18) % 2 == 0 else -0.18)
            candles.append({
                "open_time": i * 86400,
                "close_time": (i + 1) * 86400,
                "open": op,
                "high": max(op, close) + 1.0,
                "low": min(op, close) - 1.0,
                "close": close,
            })
            price = close
        return candles

    def test_insufficient_history_is_explicit(self):
        result = run_validation([])
        self.assertEqual(result["status"], "insufficient_history")

    def test_walk_forward_costs_and_regimes_are_reported(self):
        result = run_validation(self._candles())
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["walk_forward"]), 4)
        self.assertTrue(result["walk_forward"][0]["test_start"].startswith("1970-"))
        self.assertEqual(set(result["cost_sensitivity"]["left_pullback_long"]),
                         {"1_bps_each_side", "2_bps_each_side",
                          "5_bps_each_side", "10_bps_each_side"})
        self.assertIn("bull", result["regime_analysis"]["left_pullback_long"])
        self.assertFalse(result["regime_coverage"]["lookahead"])
        self.assertFalse(result["methodology"]["strategy_weights_changed"])

    def test_report_reads_nested_fold_metrics(self):
        report = render({}, {}, {"direction_weights_pct": {}, "strategies": {}},
                        validation={"status": "ok", "candle_count": 300,
                                    "walk_forward": [{"fold": 1, "test_start": "2025-01-01",
                                                      "test_end": "2025-03-01", "bar_count": 40,
                                                      "strategies": {"left_pullback_long": {
                                                          "metrics": {"trade_count": 5,
                                                                      "expectancy_r": 0.2,
                                                                      "profit_factor": 1.3,
                                                                      "status": "low_sample"},
                                                          "regimes": {}}}}],
                                    "regime_analysis": {}, "regime_coverage": {},
                                    "cost_sensitivity": {}, "limitations": []})
        self.assertIn("left_pullback_long：5笔", report)
        self.assertIn("2025-01-01 至 2025-03-01", report)

    def test_regime_labels_require_trailing_200_sessions(self):
        self.assertEqual(_regime_by_date(self._candles(199)), {})
        self.assertEqual(len(_regime_by_date(self._candles(200))), 1)


if __name__ == "__main__":
    unittest.main()
