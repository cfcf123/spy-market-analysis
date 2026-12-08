import unittest
from datetime import datetime, timezone
from spy.calendar import session_state


class CalendarTests(unittest.TestCase):
    def test_overnight_is_not_mislabeled_premarket(self):
        now=datetime(2026,12,8,8,0,tzinfo=timezone.utc)  # 03:00 New York
        result=session_state(now)
        self.assertEqual(result["state"],"overnight_closed")
        self.assertFalse(result["is_regular"])


if __name__=="__main__":
    unittest.main()
