import unittest
from spy.indicators import calculate, ema, rsi


def sample(n=240):
    out=[]
    for i in range(n):
        c=100+i*.1
        out.append({"open_time":i*60,"close_time":i*60,"open":c-.05,"high":c+.2,
                    "low":c-.2,"close":c,"volume":1000})
    return out


class IndicatorTests(unittest.TestCase):
    def test_ema_needs_history(self):
        self.assertIsNone(ema([1,2,3],5))

    def test_rsi_bounded(self):
        self.assertLessEqual(rsi(list(map(float,range(30)))),100)

    def test_indicators(self):
        result=calculate(sample())
        self.assertEqual(result["status"],"ok")
        self.assertGreater(result["atr14"],0)
        self.assertGreater(result["swing_high_20"],result["swing_low_20"])


if __name__=="__main__":
    unittest.main()
