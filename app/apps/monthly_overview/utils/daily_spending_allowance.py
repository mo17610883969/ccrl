from decimal import Decimal
from django.utils import timezone

from apps.common.functions.dates import (
    remaining_days_in_month,
    remaining_days_in_billing_cycle,
)


def calculate_daily_allowance_currency(
    currency_totals, month=None, year=None, billing_cycle_start_day=1
):
    """
    Calculate daily spending allowance based on currency totals.

    Args:
        currency_totals (dict): Result from calculate_currency_totals function
        month (int, optional): Month to calculate for. Defaults to current month.
        year (int, optional): Year to calculate for. Defaults to current year.
        billing_cycle_start_day (int): Day of month the billing cycle starts on
            (1-28). Defaults to 1, which means the natural calendar month.

    Returns:
        dict: Daily allowance per currency, or empty dict if not current period
    """
    # If month/year not provided, use current date
    current_date = timezone.localdate(timezone.now())
    if month is None:
        month = current_date.month
    if year is None:
        year = current_date.year

    # Only calculate if we're looking at the current month
    if current_date.month != month or current_date.year != year:
        return {}

    # Calculate remaining days — use billing cycle if start_day != 1
    if billing_cycle_start_day and billing_cycle_start_day != 1:
        remaining_days = remaining_days_in_billing_cycle(
            current_date=current_date,
            billing_cycle_start_day=billing_cycle_start_day,
        )
    else:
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
