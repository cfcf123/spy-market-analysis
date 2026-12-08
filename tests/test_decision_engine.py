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
    def _inputs(self, quote=120, stale_intraday=False):
        rows=candles()
        frames={tf:{"status":"ok","candles":rows} for tf in ("1M","1w","1d","1h","15m")}
        qframes={tf:{"status":"usable"} for tf in ("1M","1w","1d","1h","15m")}
        if stale_intraday:
            qframes["1h"]={"status":"unavailable"}
            qframes["15m"]={"status":"unavailable"}
        data={"reference_price":{"price":quote,"execution_allowed":True},"timeframes":frames}
        quality={"session":{"is_regular":True},"symbols":{"SPY":{"timeframes":qframes}}}
        return data,quality

    def test_direction_weights_total_100(self):
        data,quality=self._inputs()
        result=analyze(data,quality)
        self.assertAlmostEqual(sum(result["direction_weights_pct"].values()),100,places=1)

    def test_four_strategy_weights_sum_100_when_available(self):
        data,quality=self._inputs()
        result=analyze(data,quality)
        weights=result["strategy_weights_pct"]
        if weights is not None:
            self.assertEqual(set(weights),set(("left_pullback_long","right_breakout_long","left_rebound_short","right_breakdown_short")))
            self.assertAlmostEqual(sum(weights.values()),100,places=1)

    def test_stale_intraday_frames_are_excluded_from_analysis(self):
        data,quality=self._inputs(stale_intraday=True)
        result=analyze(data,quality)
        self.assertNotIn("1h",result["timeframe_evidence"])
        self.assertNotIn("15m",result["timeframe_evidence"])
        self.assertEqual(result["market_structure"]["timeframe"],"1d")
        self.assertEqual(set(result["excluded_timeframes"]),{"1h","15m"})

    def test_short_setups_are_not_assumed_executable(self):
        data,quality=self._inputs()
        result=analyze(data,quality)
        for key in ("left_rebound_short","right_breakdown_short"):
            item=result["strategies"].get(key,{})
            if item.get("status")=="conditional":
                self.assertIn("observation_only",item["execution_permission"])

    def test_missing_quote_disables_execution(self):
        data,quality=self._inputs(quote=None)
        data["reference_price"]["execution_allowed"]=False
        result=analyze(data,quality)
        self.assertEqual(result["execution_state"],"observe_only")


if __name__=="__main__":
    unittest.main()
