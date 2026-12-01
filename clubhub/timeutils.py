from datetime import timedelta, timezone

EST = timezone(timedelta(hours=-5), "EST")


def as_utc(value):
    """Postgres returns aware times; SQLite's local-preview values are naive UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def as_est(value):
    return as_utc(value).astimezone(EST)
