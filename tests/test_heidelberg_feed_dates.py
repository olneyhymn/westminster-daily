import datetime as dt
import unittest
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET

from generate_heidelberg_feed import EASTERN, URL, build_feed


class HeidelbergFeedDates(unittest.TestCase):
    def test_rollover(self):
        # The 2028 cycle has 53 Sundays. Its two week-52 Sundays share a GUID.
        late_2026 = (tuple(range(52, 44, -1)), "2026-12-27", "2026-11-08")
        first_2027 = ((1, *range(52, 45, -1)), "2027-01-03", "2026-11-15")
        late_2028 = (tuple(range(52, 44, -1)), "2028-12-24", "2028-11-05")
        first_2029 = ((1, *range(52, 45, -1)), "2029-01-07", "2028-11-12")
        cases = (
            ("2026-12-27T05:00:00+00:00", late_2026),
            ("2027-01-01T16:00:00+00:00", late_2026),
            ("2027-01-03T04:59:59+00:00", late_2026),  # Still January 2 in New York.
            ("2027-01-03T05:00:00+00:00", first_2027),
            ("2028-12-31T17:00:00+00:00", late_2028),
            ("2029-01-07T17:00:00+00:00", first_2029),
        )
        for instant, (weeks, newest, oldest) in cases:
            with self.subTest(instant=instant):
                now = dt.datetime.fromisoformat(instant)
                items, published = self.read_feed(now)
                self.assertEqual(
                    [item.findtext("guid") for item in items],
                    [f"{URL}/week-{week:02d}/" for week in weeks],
                )
                latest = dt.date.fromisoformat(newest)
                oldest_date = dt.date.fromisoformat(oldest)
                # The repeated week 52 in 2028 leaves a two-week gap at rollover.
                regular_gap = dt.timedelta(weeks=1)
                dates = [date.date() for date in published]
                earlier = [oldest_date + i * regular_gap for i in reversed(range(7))]
                self.assertEqual(dates, [latest, *earlier])

    def test_publication_uses_sundays_offset_not_build_days(self):
        now = dt.datetime.fromisoformat("2027-03-14T12:00:00+00:00")
        _, values = self.read_feed(now)
        self.assertEqual(values[0].utcoffset(), dt.timedelta(hours=-5))
        self.assertEqual(values[1].utcoffset(), dt.timedelta(hours=-5))
        later = dt.datetime.fromisoformat("2027-03-21T12:00:00+00:00")
        _, values = self.read_feed(later)
        self.assertEqual(values[0].utcoffset(), dt.timedelta(hours=-4))
        self.assertEqual(values[1].utcoffset(), dt.timedelta(hours=-5))

    def read_feed(self, now):
        items = ET.fromstring(build_feed(now).rss_str()).findall("./channel/item")
        self.assertEqual(len(items), 8)
        self.assertEqual(len({item.findtext("guid") for item in items}), 8)
        published = []
        for item in items:
            self.assertEqual(item.findtext("guid"), item.findtext("link"))
            self.assertTrue(item.findtext("description"))
            date = parsedate_to_datetime(item.findtext("pubDate"))
            self.assertLessEqual(date, now)
            local = date.astimezone(EASTERN)
            self.assertEqual(local.weekday(), 6)
            self.assertEqual(local.time(), dt.time.min)
            published.append(local)
        self.assertEqual(published, sorted(published, reverse=True))
        return items, published
