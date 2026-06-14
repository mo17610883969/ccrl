from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings

from apps.currencies.models import Currency
from apps.monthly_overview.utils.daily_spending_allowance import (
    calculate_daily_allowance_currency,
)


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
    WHITENOISE_AUTOREFRESH=True,
)
class CalculateDailyAllowanceBillingCycleTests(TestCase):
    """Tests for calculate_daily_allowance_currency with billing_cycle_start_day."""

    def setUp(self):
        self.currency = Currency.objects.create(
            code="USD", name="US Dollar", decimal_places=2, prefix="$ "
        )

    def _make_totals(self, total_final):
        """Build a minimal currency_totals dict."""
        return {
            self.currency.id: {
                "currency": {"code": "USD", "prefix": "$ ", "suffix": "", "decimal_places": 2},
                "total_final": total_final,
            }
        }

    # ── Non-current month always returns {} ─────────────────────────

    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.localdate",
        return_value=date(2026, 6, 15),
    )
    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.now",
        return_value=date(2026, 6, 15),
    )
    def test_non_current_month_returns_empty(self, mock_now, mock_localdate):
        totals = self._make_totals(Decimal("300"))
        result = calculate_daily_allowance_currency(
            totals, month=5, year=2026, billing_cycle_start_day=15
        )
        self.assertEqual(result, {})

    # ── Calendar month (start_day=1) ────────────────────────────────

    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.localdate",
        return_value=date(2026, 6, 10),
    )
    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.now",
        return_value=date(2026, 6, 10),
    )
    def test_calendar_month_june_10(self, mock_now, mock_localdate):
        """June has 30 days, today is 10th → 21 remaining. 210/21 = 10."""
        totals = self._make_totals(Decimal("210"))
        result = calculate_daily_allowance_currency(totals, month=6, year=2026)
        self.assertEqual(result[self.currency.id]["amount"], Decimal("10"))

    # ── Billing cycle (start_day=15) ────────────────────────────────

    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.localdate",
        return_value=date(2026, 6, 20),
    )
    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.now",
        return_value=date(2026, 6, 20),
    )
    def test_billing_cycle_day_after_start(self, mock_now, mock_localdate):
        """Today Jun 20, cycle Jun 15–Jul 14, 25 days remaining. 250/25 = 10."""
        totals = self._make_totals(Decimal("250"))
        result = calculate_daily_allowance_currency(
            totals, month=6, year=2026, billing_cycle_start_day=15
        )
        self.assertEqual(result[self.currency.id]["amount"], Decimal("10"))

    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.localdate",
        return_value=date(2026, 6, 10),
    )
    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.now",
        return_value=date(2026, 6, 10),
    )
    def test_billing_cycle_before_start_day(self, mock_now, mock_localdate):
        """Today Jun 10, cycle May 15–Jun 14, 5 days remaining. 100/5 = 20."""
        totals = self._make_totals(Decimal("100"))
        result = calculate_daily_allowance_currency(
            totals, month=6, year=2026, billing_cycle_start_day=15
        )
        self.assertEqual(result[self.currency.id]["amount"], Decimal("20"))

    # ── Negative total_final → excluded ─────────────────────────────

    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.localdate",
        return_value=date(2026, 6, 20),
    )
    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.now",
        return_value=date(2026, 6, 20),
    )
    def test_negative_total_excluded(self, mock_now, mock_localdate):
        totals = self._make_totals(Decimal("-50"))
        result = calculate_daily_allowance_currency(
            totals, month=6, year=2026, billing_cycle_start_day=15
        )
        self.assertEqual(result, {})

    # ── Cross-year boundary ─────────────────────────────────────────

    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.localdate",
        return_value=date(2026, 12, 20),
    )
    @patch(
        "apps.monthly_overview.utils.daily_spending_allowance.timezone.now",
        return_value=date(2026, 12, 20),
    )
    def test_cross_year_december(self, mock_now, mock_localdate):
        """Today Dec 20, cycle Dec 15–Jan 14, 26 days remaining. 260/26 = 10."""
        totals = self._make_totals(Decimal("260"))
        result = calculate_daily_allowance_currency(
            totals, month=12, year=2026, billing_cycle_start_day=15
        )
        self.assertEqual(result[self.currency.id]["amount"], Decimal("10"))
