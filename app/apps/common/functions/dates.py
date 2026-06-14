import datetime
import calendar
from calendar import monthrange


def remaining_days_in_month(year, month, current_date: datetime.date):
    # Get the number of days in the given month
    _, days_in_month = calendar.monthrange(year, month)

    # Check if the given month and year match the current month and year
    if current_date.year == year and current_date.month == month:
        # Calculate remaining days
        remaining_days = days_in_month - current_date.day + 1
    else:
        # If not the current month, return the total number of days in the month
        remaining_days = days_in_month

    return remaining_days


def billing_cycle_range(year, month, billing_cycle_start_day):
    """
    Return the (start, end) dates of the billing cycle that overlaps with the
    given month/year, where the cycle starts on *billing_cycle_start_day*.

    The cycle runs from start_day of one month through start_day - 1 of the
    next month (inclusive). When today's day-of-month >= start_day the cycle
    starts in the viewed month; otherwise it started in the previous month.
    """
    if billing_cycle_start_day == 1:
        # Natural month cycle — same as no billing cycle offset
        _, days = monthrange(year, month)
        return datetime.date(year, month, 1), datetime.date(year, month, days)

    # Determine the cycle start date relative to the viewed month
    # If the viewed month IS the current month, cycle starts on start_day
    cycle_start = datetime.date(year, month, billing_cycle_start_day)

    # Cycle end = next month's start_day minus 1 day
    if month == 12:
        next_month, next_year = 1, year + 1
    else:
        next_month, next_year = month + 1, year

    cycle_end = datetime.date(next_year, next_month, billing_cycle_start_day) - datetime.timedelta(days=1)

    return cycle_start, cycle_end


def remaining_days_in_billing_cycle(current_date: datetime.date, billing_cycle_start_day):
    """
    Calculate how many days remain (inclusive of *current_date*) in the billing
    cycle that contains *current_date*.

    A billing cycle runs from day *billing_cycle_start_day* of one month
    through day *billing_cycle_start_day* - 1 of the following month.

    If *billing_cycle_start_day* is 1, this is equivalent to the remaining
    days in the natural calendar month.
    """
    if billing_cycle_start_day == 1:
        return remaining_days_in_month(
            current_date.year, current_date.month, current_date
        )

    # Determine the start of the billing cycle containing current_date
    if current_date.day >= billing_cycle_start_day:
        cycle_start = datetime.date(
            current_date.year, current_date.month, billing_cycle_start_day
        )
    else:
        # Cycle started in the previous month
        if current_date.month == 1:
            prev_month, prev_year = 12, current_date.year - 1
        else:
            prev_month, prev_year = current_date.month - 1, current_date.year
        cycle_start = datetime.date(prev_year, prev_month, billing_cycle_start_day)

    # Cycle end is the day before the next cycle starts
    if cycle_start.month == 12:
        next_start = datetime.date(cycle_start.year + 1, 1, billing_cycle_start_day)
    else:
        next_start = datetime.date(
            cycle_start.year, cycle_start.month + 1, billing_cycle_start_day
        )
    cycle_end = next_start - datetime.timedelta(days=1)

    return (cycle_end - current_date).days + 1
