from decimal import Decimal
from django.utils import timezone

from apps.common.functions.dates import (
    remaining_days_in_month,
    billing_cycle_range,
)


def calculate_daily_allowance_currency(
    currency_totals, month=None, year=None, billing_cycle_start_day=None
):
    """
    Calculate daily spending allowance based on currency totals.

    Args:
        currency_totals (dict): Result from calculate_currency_totals function
        month (int, optional): Month to calculate for. Defaults to current month.
        year (int, optional): Year to calculate for. Defaults to current year.
        billing_cycle_start_day (int, optional): Day of month a billing cycle
            starts on (1-31). When provided, the period is the billing cycle
            anchored to the given (month, year) -- from this day of the month to
            the day before this day of the next month -- instead of the natural
            calendar month. The allowance is only returned when today falls
            inside that cycle. When None (default), the natural-month behaviour
            is used and the allowance is only returned for the current month.

    Returns:
        dict: Daily allowance per currency, or empty dict if today is outside
        the relevant period (current month, or current billing cycle).
    """
    # If month/year not provided, use current date
    current_date = timezone.localdate(timezone.now())
    if month is None:
        month = current_date.month
    if year is None:
        year = current_date.year

    if billing_cycle_start_day:
        # Billing-cycle mode: the (month, year) being viewed defines a cycle that
        # starts on `billing_cycle_start_day` and ends the day before that day in
        # the following month (handling month/year rollover). Only show the
        # allowance when today actually falls within that cycle.
        start_date, end_date = billing_cycle_range(
            year, month, billing_cycle_start_day
        )
        if not (start_date <= current_date <= end_date):
            return {}
        remaining_days = (end_date - current_date).days + 1
    else:
        # Natural-month mode (default): only calculate for the current month.
        if current_date.month != month or current_date.year != year:
            return {}
        remaining_days = remaining_days_in_month(
            current_date=current_date, month=month, year=year
        )

    # Calculate daily allowance for each currency
    result = {}

    for currency_id, data in currency_totals.items():
        # Get the total_final value, skip if not present
        total_final = data.get("total_final")
        if total_final is None:
            continue

        # Calculate daily allowance
        daily_amount = (
            total_final / remaining_days if remaining_days > 0 else Decimal("0")
        )

        # Only include positive amounts
        if daily_amount > 0:
            result[currency_id] = {"currency": data["currency"], "amount": daily_amount}

            # Include exchanged amount if available
            if "exchanged" in data and "total_final" in data["exchanged"]:
                exchanged_daily = data["exchanged"]["total_final"] / remaining_days
                if exchanged_daily > 0:
                    result[currency_id]["exchanged"] = {
                        "currency": data["exchanged"]["currency"],
                        "amount": exchanged_daily,
                    }

    return result
