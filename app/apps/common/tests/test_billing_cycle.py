import datetime
from django.test import TestCase

from apps.common.functions.dates import (
    remaining_days_in_billing_cycle,
    remaining_days_in_month,
    billing_cycle_range,
)


class RemainingDaysInBillingCycleTests(TestCase):
    """Tests for remaining_days_in_billing_cycle."""

    # ── start_day == 1 (natural month) ──────────────────────────────

    def test_start_day_1_behaves_like_remaining_days_in_month(self):
        today = datetime.date(2026, 6, 10)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=1),
            remaining_days_in_month(2026, 6, today),
        )

    # ── Mid-month cycle (start_day = 15) ────────────────────────────

    def test_mid_cycle_day_after_start(self):
        """Today is June 20, cycle is Jun 15 – Jul 14. Remaining = Jul 14 - Jun 20 + 1 = 25."""
        today = datetime.date(2026, 6, 20)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            25,
        )

    def test_mid_cycle_on_start_day(self):
        """Today is June 15, cycle is Jun 15 – Jul 14. Remaining = 30."""
        today = datetime.date(2026, 6, 15)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            30,
        )

    def test_mid_cycle_day_before_start(self):
        """Today is June 10, cycle started May 15 – Jun 14. Remaining = Jun 14 - Jun 10 + 1 = 5."""
        today = datetime.date(2026, 6, 10)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            5,
        )

    def test_mid_cycle_last_day_of_cycle(self):
        """Today is June 14, cycle is May 15 – Jun 14. Remaining = 1."""
        today = datetime.date(2026, 6, 14)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            1,
        )

    # ── Cross-year boundary ─────────────────────────────────────────

    def test_cross_year_december_to_january(self):
        """Today is Dec 20, cycle is Dec 15 – Jan 14. Remaining = Jan 14 - Dec 20 + 1 = 26."""
        today = datetime.date(2026, 12, 20)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            26,
        )

    def test_cross_year_january_before_start(self):
        """Today is Jan 5, cycle is Dec 15 – Jan 14. Remaining = Jan 14 - Jan 5 + 1 = 10."""
        today = datetime.date(2027, 1, 5)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            10,
        )

    def test_cross_year_january_on_start(self):
        """Today is Jan 15, cycle is Jan 15 – Feb 14. Remaining = 31."""
        today = datetime.date(2027, 1, 15)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            31,
        )

    # ── February handling (start_day capped at 28) ──────────────────

    def test_feb_leap_year_on_start(self):
        """Today is Feb 15 2028 (leap year), cycle Feb 15 – Mar 14. Remaining = 29."""
        today = datetime.date(2028, 2, 15)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            29,
        )

    def test_feb_non_leap_year_before_start(self):
        """Today is Feb 10 2027 (non-leap), cycle Jan 15 – Feb 14. Remaining = 5."""
        today = datetime.date(2027, 2, 10)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=15),
            5,
        )

    def test_start_day_28_feb_non_leap(self):
        """Today is Feb 28 2027 (non-leap), cycle starts Feb 28 – Mar 27. Remaining = 28."""
        today = datetime.date(2027, 2, 28)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=28),
            28,
        )

    # ── Edge: start_day = 2 (almost natural month) ──────────────────

    def test_start_day_2_middle_of_month(self):
        """Today is June 15, cycle Jun 2 – Jul 1. Remaining = Jul 1 - Jun 15 + 1 = 17."""
        today = datetime.date(2026, 6, 15)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=2),
            17,
        )

    def test_start_day_2_on_day_1(self):
        """Today is June 1, cycle May 2 – Jun 1. Remaining = 1."""
        today = datetime.date(2026, 6, 1)
        self.assertEqual(
            remaining_days_in_billing_cycle(today, billing_cycle_start_day=2),
            1,
        )


class BillingCycleRangeTests(TestCase):
    """Tests for billing_cycle_range."""

    def test_natural_month(self):
        start, end = billing_cycle_range(2026, 6, billing_cycle_start_day=1)
        self.assertEqual(start, datetime.date(2026, 6, 1))
        self.assertEqual(end, datetime.date(2026, 6, 30))

    def test_billing_cycle_mid_month(self):
        start, end = billing_cycle_range(2026, 6, billing_cycle_start_day=15)
        self.assertEqual(start, datetime.date(2026, 6, 15))
        self.assertEqual(end, datetime.date(2026, 7, 14))

    def test_billing_cycle_december_crosses_year(self):
        start, end = billing_cycle_range(2026, 12, billing_cycle_start_day=15)
        self.assertEqual(start, datetime.date(2026, 12, 15))
        self.assertEqual(end, datetime.date(2027, 1, 14))

    def test_billing_cycle_february_leap(self):
        start, end = billing_cycle_range(2028, 2, billing_cycle_start_day=15)
        self.assertEqual(start, datetime.date(2028, 2, 15))
        self.assertEqual(end, datetime.date(2028, 3, 14))
