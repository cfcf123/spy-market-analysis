import unittest
import time
from spy.validator import validate


class ValidatorTests(unittest.TestCase):
    def test_rejects_non_spy(self):
        with self.assertRaises(ValueError):
            validate({"symbol":"BTCUSDT"})

    def test_closed_market_is_not_error(self):
        result=validate({"symbol":"SPY","reference_price":{},"timeframes":{}})
        self.assertIn(result["session"]["state"],("closed_or_holiday","overnight_closed","pre_market","after_hours","regular"))

    def test_rejects_forming_intraday_candle(self):
        now=int(time.time())
        rows=[]
        for i in range(40):
            rows.append({"open_time":now-3600*(40-i),"close_time":now+10 if i==39 else now-3600*(39-i),
                "open":100,"high":101,"low":99,"close":100.5,"volume":1000})
        data={"symbol":"SPY","reference_price":{},"timeframes":{"15m":{"status":"ok","candles":rows}}}
        with self.assertRaisesRegex(ValueError,"forming/future candle"):
            validate(data)


if __name__=="__main__":
    unittest.main()
