import unittest
from unittest.mock import patch

from spy.collector import CHARTS, _fetch_massive_chart
from spy.massive import (
    MassiveAPIError, _timestamp_seconds, fetch_aggs, fetch_last_trade,
)


class MassiveAdapterTests(unittest.TestCase):
    def test_timestamp_units(self):
        self.assertEqual(_timestamp_seconds(1_800_000_000), 1_800_000_000)
        self.assertEqual(_timestamp_seconds(1_800_000_000_000), 1_800_000_000)
        self.assertEqual(_timestamp_seconds(1_800_000_000_000_000_000), 1_800_000_000)

    @patch("spy.massive._request_json")
    def test_fetch_aggs_normalizes_unadjusted_delayed_bars(self, request):
        request.return_value = {
            "status": "DELAYED",
            "results": [
                {"t": 1_800_000_000_000, "o": 600, "h": 602, "l": 599,
                 "c": 601, "v": 1234, "vw": 600.5, "n": 42},
                {"t": 1_800_000_900_000, "o": 601, "h": 603, "l": 600,
                 "c": 602, "v": 2345},
            ],
        }
        result = fetch_aggs("15m", 60, api_key="test-key")
        self.assertEqual(result["provider_status"], "DELAYED")
        self.assertEqual(result["price_adjustment"], "unadjusted_ohlc")
        self.assertEqual(result["candles"][0]["open_time"], 1_800_000_000)
        self.assertEqual(result["candles"][0]["close"], 601.0)
        self.assertIsNone(result["candles"][1]["vwap"])
        args = request.call_args.args
        self.assertIn("/range/15/minute/", args[0])
        self.assertEqual(request.call_args.args[1]["adjusted"], "false")

    @patch("spy.massive._request_json")
    def test_fetch_aggs_rejects_empty_or_unexpected_status(self, request):
        request.return_value = {"status": "ERROR", "results": []}
        with self.assertRaises(MassiveAPIError):
            fetch_aggs("60m", 60, api_key="test-key")

    @patch("spy.massive._request_json")
    def test_fetch_last_trade_normalizes_nanosecond_timestamp(self, request):
        request.return_value = {
            "status": "OK",
            "results": {"p": 601.25, "t": 1_800_000_000_000_000_000},
        }
        result = fetch_last_trade(api_key="test-key")
        self.assertEqual(result["price"], 601.25)
        self.assertEqual(result["timestamp"], 1_800_000_000)
        self.assertEqual(result["provider_status"], "OK")


    @patch("spy.massive._request_json")
    def test_fetch_aggs_follows_next_url_pages(self, request):
        first = {
            "status": "OK",
            "results": [{"t": 1_800_000_000_000, "o": 600, "h": 602,
                         "l": 599, "c": 601, "v": 1234}],
            "next_url": "https://api.massive.com/v2/aggs/ticker/SPY/range/15/minute/page2?cursor=test",
        }
        second = {
            "status": "DELAYED",
            "results": [{"t": 1_800_000_900_000, "o": 601, "h": 603,
                         "l": 600, "c": 602, "v": 2345}],
        }
        request.side_effect = [first, second]
        result = fetch_aggs("15m", 60, api_key="test-key")
        self.assertEqual(request.call_count, 2)
        self.assertEqual(result["pagination_pages"], 2)
        self.assertEqual(result["provider_status"], "DELAYED")
        self.assertEqual(len(result["candles"]), 2)
        self.assertTrue(request.call_args_list[1].args[0].startswith("https://api.massive.com/"))

    @patch("spy.collector.fetch_aggs")
    @patch("spy.collector._closed_candles")
    def test_stale_massive_intraday_bars_are_rejected_for_yahoo_fallback(self, closed, aggs):
        aggs.return_value = {"candles": [{"open_time": 1, "close_time": 2},
                                        {"open_time": 3, "close_time": 4}]}
        closed.return_value = aggs.return_value["candles"]
        with self.assertRaisesRegex(ValueError, "stale"):
            _fetch_massive_chart("60m", 730, "SPY")

    def test_hourly_lookback_is_bounded_for_massive_base_aggregate_limit(self):
        self.assertEqual(CHARTS["1h"], ("60m", 90))
        self.assertEqual(CHARTS["15m"], ("15m", 59))

    def test_rejects_unsupported_interval(self):
        with self.assertRaises(ValueError):
            fetch_aggs("1d", 30, api_key="test-key")


if __name__ == "__main__":
    unittest.main()
