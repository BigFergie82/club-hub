"""Bounded, concrete recurring dates; no background scheduler is required."""
from calendar import monthrange
from datetime import timedelta, timezone

FREQUENCIES = [("none", "Does not repeat"), ("daily", "Daily"), ("weekly", "Weekly"),
               ("biweekly", "Every two weeks"), ("monthly", "Monthly")]
MAX_OCCURRENCES = 104


def occurrence(start, frequency, position):
    if frequency == "monthly":
        month_index = start.year * 12 + start.month - 1 + position
        year, month = divmod(month_index, 12)
        month += 1
        return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))
    return start + timedelta(days={"daily": 1, "weekly": 7, "biweekly": 14}[frequency] * position)


def recurring_dates(start, frequency, end):
    if end < start.date() or (end - start.date()).days > 730:
        raise ValueError("Choose an end date on or after the first date, within two years.")
    dates = []
    for position in range(MAX_OCCURRENCES + 1):
        try:
            value = occurrence(start, frequency, position)
        except (ValueError, OverflowError):
            break
        if value.date() > end:
            break
        try:
            dates.append(value.astimezone(timezone.utc))
        except OverflowError:
            raise ValueError("Choose an earlier end date or time.") from None
    if len(dates) > MAX_OCCURRENCES:
        raise ValueError("A series can contain at most 104 dates. Choose an earlier end date.")
    if len(dates) < 2:
        raise ValueError("Choose an end date that includes at least two occurrences.")
    return dates
