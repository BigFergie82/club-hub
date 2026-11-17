from datetime import timezone


def as_utc(value):
    """Postgres returns aware times; SQLite's local-preview values are naive UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
