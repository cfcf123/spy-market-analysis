import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from spy.macro_calendar import _parse_ics_datetime, _decorate, _bls_events


class MacroCalendarTests(unittest.TestCase):
    def test_parse_bls_eastern_timestamp(self):
        dt=_parse_ics_datetime("DTSTART;TZID=America/New_York:20261210T083000")
        self.assertEqual(dt.isoformat(),"2026-12-10T08:30:00-05:00")

    def test_parse_utc_timestamp(self):
        dt=_parse_ics_datetime("DTSTART:20261210T133000Z")
        self.assertEqual(dt.isoformat(),"2026-12-10T08:30:00-05:00")

    def test_event_time_converts_to_singapore(self):
        event={"scheduled_at_et":"2026-12-10T08:30:00-05:00","time_precision":"exact"}
        result=_decorate(event,datetime(2026,12,10,12,0,tzinfo=timezone.utc))
        self.assertEqual(result["scheduled_at_sgt"],"2026-12-10T21:30:00+08:00")
        self.assertEqual(result["alert_state"],"pre_event_warning")

    @patch("spy.macro_calendar._fetch")
    def test_bls_html_fallback_when_ics_is_blocked(self, fetch):
        html="<table><tr><td>Thursday, December 10, 2026</td><td>08:30 AM</td><td>Consumer Price Index for November 2026</td></tr></table>"
        fetch.side_effect=[RuntimeError("blocked"),(html,"fixture")]
        result=_bls_events(datetime(2026,12,8,tzinfo=timezone.utc))
        self.assertEqual(result["status"],"partial")
        self.assertEqual(len(result["events"]),1)
        self.assertEqual(result["events"][0]["event"],"CPI")
        self.assertEqual(result["events"][0]["scheduled_at_et"],"2026-12-10T08:30:00-05:00")

    def test_date_only_event_does_not_invent_release_time(self):
        event={"scheduled_at_et":"2026-12-09T00:00:00-05:00","time_precision":"date_only"}
        result=_decorate(event,datetime(2026,12,8,tzinfo=timezone.utc))
        self.assertEqual(result["alert_state"],"date_only_watch")
        self.assertTrue(result["scheduled_at_sgt"].endswith("+08:00"))


if __name__=="__main__":
    unittest.main()
