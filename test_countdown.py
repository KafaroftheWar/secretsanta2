from __future__ import annotations

import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from countdown import due_events, events_for_new_year, next_event, target_new_year


TZ = ZoneInfo("Asia/Krasnoyarsk")


class CountdownTests(unittest.TestCase):
    def test_schedule_uses_midnight_new_year(self):
        target = target_new_year(datetime(2026, 12, 11, tzinfo=TZ))
        events = events_for_new_year(target)

        self.assertEqual(target, datetime(2027, 1, 1, tzinfo=TZ))
        self.assertEqual(
            [event.scheduled_at.isoformat() for event in events],
            [
                "2026-12-18T00:00:00+07:00",
                "2026-12-25T00:00:00+07:00",
                "2026-12-27T00:00:00+07:00",
                "2026-12-29T00:00:00+07:00",
                "2026-12-30T00:00:00+07:00",
                "2026-12-31T00:00:00+07:00",
                "2026-12-31T23:00:00+07:00",
                "2027-01-01T00:00:00+07:00",
            ],
        )

    def test_due_events_include_the_exact_milestone(self):
        now = datetime(2026, 12, 31, 23, tzinfo=TZ)
        self.assertEqual(
            [event.slug for event in due_events(now)],
            ["14-days", "7-days", "5-days", "3-days", "2-days", "1-day", "1-hour"],
        )

    def test_new_year_milestone_starts_the_next_year_countdown(self):
        now = datetime(2027, 1, 1, tzinfo=TZ)
        self.assertEqual(
            [event.slug for event in due_events(now)],
            ["14-days", "7-days", "5-days", "3-days", "2-days", "1-day", "1-hour", "new-year"],
        )
        self.assertEqual(next_event(now).scheduled_at, datetime(2027, 12, 18, tzinfo=TZ))


if __name__ == "__main__":
    unittest.main()
