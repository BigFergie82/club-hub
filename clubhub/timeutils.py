from datetime import timezone
from zoneinfo import ZoneInfo

# US Eastern Time: EST (UTC−5) in winter, EDT (UTC−4) during daylight saving time.
LOCAL_TZ = ZoneInfo("America/New_York")


def as_utc(value):
    """Postgres returns aware times; SQLite's local-preview values are naive UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def as_local(value):
    """Convert a stored instant to Eastern Time, with the correct EST/EDT offset for its date."""
    return as_utc(value).astimezone(LOCAL_TZ)
