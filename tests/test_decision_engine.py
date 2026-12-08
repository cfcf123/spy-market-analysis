import unittest
from spy.decision_engine import analyze


def candles(n=240):
    out=[]
    for i in range(n):
        c=100+i*.05
        out.append({"open_time":i*3600,"close_time":i*3600,"open":c-.1,"high":c+.5,
                    "low":c-.5,"close":c,"volume":10000})
    return out


class DecisionTests(unittest.TestCase):
    def _run(self, quote=120):
        rows=candles()
        frames={tf:{"status":"ok","candles":rows} for tf in ("1M","1w","1d","1h","15m")}
        return analyze({"reference_price":{"price":quote,"execution_allowed":True},"timeframes":frames},
                       {"session":{"is_regular":True}})

    def test_direction_weights_total_100(self):
        result=self._run()
        self.assertAlmostEqual(sum(result["direction_weights_pct"].values()),100,places=1)

    def test_four_strategy_weights_are_separate_and_sum_100_when_available(self):
        result=self._run()
        weights=result["strategy_weights_pct"]
        if weights is not None:
            self.assertEqual(set(weights),set(("left_pullback_long","right_breakout_long","left_rebound_short","right_breakdown_short")))
            self.assertAlmostEqual(sum(weights.values()),100,places=1)

    def test_short_setups_are_not_assumed_executable(self):
        result=self._run()
        for key in ("left_rebound_short","right_breakdown_short"):
            item=result["strategies"].get(key,{})
            if item.get("status")=="conditional":
                self.assertIn("observation_only",item["execution_permission"])

    def test_missing_quote_disables_execution(self):
        rows=candles()
        frames={tf:{"status":"ok","candles":rows} for tf in ("1M","1w","1d","1h","15m")}
        result=analyze({"reference_price":{"price":None,"execution_allowed":False},"timeframes":frames},
                       {"session":{"is_regular":True}})
        self.assertEqual(result["execution_state"],"observe_only")


if __name__=="__main__":
    unittest.main()
