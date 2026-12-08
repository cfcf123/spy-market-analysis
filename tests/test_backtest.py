import unittest
from spy.backtest import _summarize, _exit_trade, _retest_entry, run_backtests


class BacktestTests(unittest.TestCase):
    def test_summary_metrics(self):
        result=_summarize([
            {"net_r":1.0,"holding_days":2},
            {"net_r":-1.0,"holding_days":4},
            {"net_r":0.5,"holding_days":3},
        ])
        self.assertEqual(result["trade_count"],3)
        self.assertAlmostEqual(result["win_rate_pct"],66.67,places=2)
        self.assertAlmostEqual(result["expectancy_r"],1/6,places=4)
        self.assertEqual(result["status"],"low_sample")

    def test_same_bar_stop_and_target_resolves_stop_first(self):
        candles=[{"open":100,"high":110,"low":90,"close":100}]
        exit_price,idx,reason=_exit_trade(candles,0,"long",100,95,105)
        self.assertEqual(exit_price,95)
        self.assertEqual(reason,"stop")

    def test_short_same_bar_ambiguity_resolves_stop_first(self):
        candles=[{"open":100,"high":110,"low":90,"close":100}]
        exit_price,idx,reason=_exit_trade(candles,0,"short",100,105,95)
        self.assertEqual(exit_price,105)
        self.assertEqual(reason,"stop")

    def test_right_breakout_requires_retest_before_entry(self):
        candles=[]
        for i in range(24):
            candles.append({"open_time":i*86400,"close_time":(i+1)*86400,
                "open":95,"high":100,"low":90,"close":95})
        candles[20].update({"open":100,"high":103,"low":99,"close":102})
        candles[21].update({"open":101,"high":102,"low":100.2,"close":101})
        result=_retest_entry("right_breakout_long",candles,20,10)
        self.assertEqual(result[0],22)
        self.assertEqual(result[1],95.5)
        self.assertEqual(result[2],"breakout_close_then_retest_hold")

    def test_default_exit_is_capped_at_three_sessions(self):
        candles = [
            {"open":100,"high":101,"low":99,"close":100},
            {"open":100,"high":101,"low":99,"close":100},
            {"open":100,"high":101,"low":99,"close":100},
            {"open":100,"high":101,"low":99,"close":100},
            {"open":100,"high":101,"low":99,"close":100},
        ]
        exit_price, idx, reason = _exit_trade(candles, 0, "long", 100, 90, 120)
        self.assertEqual(idx, 2)
        self.assertEqual(reason, "time_exit")

    def test_insufficient_history_is_reported(self):
        result=run_backtests([])
        self.assertEqual(result["status"],"insufficient_history")
        self.assertEqual(result["candle_count"],0)


if __name__=="__main__":
    unittest.main()
