import unittest
from spy.validation import run_validation


class ValidationTests(unittest.TestCase):
    def test_insufficient_history_is_explicit(self):
        result = run_validation([])
        self.assertEqual(result["status"], "insufficient_history")

    def test_walk_forward_and_cost_scenarios_are_reported(self):
        candles = []
        price = 100.0
        for i in range(320):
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
        result = run_validation(candles)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["walk_forward"]), 4)
        self.assertEqual(set(result["cost_sensitivity"]["left_pullback_long"]),
                         {"1_bps_each_side", "2_bps_each_side",
                          "5_bps_each_side", "10_bps_each_side"})
        self.assertFalse(result["methodology"]["strategy_weights_changed"])


if __name__ == "__main__":
    unittest.main()
