import datetime
import calendar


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


def billing_cycle_range(year, month, start_day):
    """
    Return the start and end dates of the billing cycle anchored to a month.

    A billing cycle begins on ``start_day`` of the given (year, month) and ends
    on the day before ``start_day`` of the following month. This handles the
    month boundary (and the December -> January year rollover) as well as
    ``start_day`` values that exceed the length of a boundary month (e.g. a
    start day of 31 in February), in which case the day is clamped to the last
    valid day of that month.

    Args:
        year (int): Year the cycle starts in.
        month (int): Month the cycle starts in (1-12).
        start_day (int): Day of month the cycle starts on (1-31).

    Returns:
        tuple[datetime.date, datetime.date]: ``(start_date, end_date)``,
        both inclusive.
    """
    days_in_start_month = calendar.monthrange(year, month)[1]
    start_date = datetime.date(year, month, min(start_day, days_in_start_month))

    next_month = 1 if month == 12 else month + 1
    next_year = year + 1 if month == 12 else year

    days_in_next_month = calendar.monthrange(next_year, next_month)[1]
    next_cycle_start = datetime.date(
        next_year, next_month, min(start_day, days_in_next_month)
    )

    end_date = next_cycle_start - datetime.timedelta(days=1)

    return start_date, end_date
