import unittest
from unittest.mock import patch
from spy.context import _one


class ContextTests(unittest.TestCase):
    @patch("spy.context.fetch_chart")
    def test_context_uses_latest_completed_daily_bar(self, fetch):
        fetch.return_value={"status":"ok","source":"fixture","candles":[
            {"close_time":1000,"close":10.0},{"close_time":2000,"close":10.5}]}
        result=_one("QQQ")
        self.assertEqual(result["status"],"ok")
        self.assertEqual(result["close"],10.5)
        self.assertEqual(result["change_pct"],5.0)
        self.assertEqual(result["source"],"fixture")

    @patch("spy.context.fetch_chart")
    def test_treasury_yield_index_is_scaled_to_percent(self, fetch):
        fetch.return_value={"status":"ok","source":"fixture","candles":[
            {"close_time":1000,"close":42.0},{"close_time":2000,"close":43.5}]}
        result=_one("^TNX")
        self.assertEqual(result["close"],43.5)
        self.assertEqual(result["previous_close"],42.0)

    @patch("spy.context.fetch_chart")
    def test_unavailable_context_is_not_fabricated(self, fetch):
        fetch.return_value={"status":"unavailable","source":None,"errors":["offline"]}
        result=_one("^VIX")
        self.assertEqual(result["status"],"unavailable")
        self.assertIsNone(result.get("close"))


if __name__=="__main__":
    unittest.main()
