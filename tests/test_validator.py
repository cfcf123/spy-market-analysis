import unittest
from spy.validator import validate


class ValidatorTests(unittest.TestCase):
    def test_rejects_non_spy(self):
        with self.assertRaises(ValueError):
            validate({"symbol":"BTCUSDT"})

    def test_closed_market_is_not_error(self):
        result=validate({"symbol":"SPY","reference_price":{},"timeframes":{}})
        self.assertIn(result["session"]["state"],("closed_or_holiday","pre_market","after_hours","regular"))


if __name__=="__main__":
    unittest.main()
