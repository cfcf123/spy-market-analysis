import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from spy.news import _impact, collect_news


class NewsTests(unittest.TestCase):
    def test_high_impact_classification(self):
        self.assertEqual(_impact("Fed rate decision", ""), "high")

    def test_medium_impact_classification(self):
        self.assertEqual(_impact("Retail sales report", ""), "medium")

    def test_low_impact_classification(self):
        self.assertEqual(_impact("A general market commentary", ""), "low")

    @patch("spy.news._fetch")
    def test_recent_rss_item_is_timestamped_and_unverified(self, fetch):
        now = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
        pub = (now - timedelta(hours=2)).strftime("%a, %d %b %Y %H:%M:%S +0000")
        xml = f"""<rss><channel><item><title>Fed rate decision</title><link>https://example.com/a</link><pubDate>{pub}</pubDate><description>Fed policy update</description><source>Example News</source></item></channel></rss>"""
        fetch.return_value = xml.encode()
        result = collect_news(now=now)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["verification"], "headline_only_requires_primary_source_check")
        self.assertEqual(result["items"][0]["potential_impact"], "high")


if __name__ == "__main__":
    unittest.main()
