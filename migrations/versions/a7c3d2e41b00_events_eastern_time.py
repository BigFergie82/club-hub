"""Reinterpret saved event times as US Eastern Time instead of fixed EST.

Before this revision, officers typed times in "EST" and the app stored them as
UTC−5 all year. A 7:00 PM July event was therefore saved as 00:00 UTC, which is
8:00 PM in New York during daylight saving time. This keeps the wall-clock time
officers typed and recalculates the UTC instant with the real EST/EDT offset.
Only events during daylight saving time change (by one hour earlier in UTC).
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from alembic import op
import sqlalchemy as sa

revision = "a7c3d2e41b00"
down_revision = "f2b51c9d0300"
branch_labels = None
depends_on = None

EASTERN = ZoneInfo("America/New_York")
FIXED_EST = timezone(timedelta(hours=-5))


def as_utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def fixed_to_eastern(value):
    """Instant saved with fixed UTC−5 → same wall-clock time in America/New_York."""
    wall = as_utc(value).astimezone(FIXED_EST).replace(tzinfo=None)
    return wall.replace(tzinfo=EASTERN).astimezone(timezone.utc)


def eastern_to_fixed(value):
    wall = as_utc(value).astimezone(EASTERN).replace(tzinfo=None)
    return wall.replace(tzinfo=FIXED_EST).astimezone(timezone.utc)


def _rewrite(convert):
    bind = op.get_bind()
    events = sa.table("events", sa.column("id", sa.Integer), sa.column("starts_at", sa.DateTime(timezone=True)))
    naive = bind.dialect.name == "sqlite"  # SQLite previews store naive UTC
    for event_id, starts_at in bind.execute(sa.select(events.c.id, events.c.starts_at)).all():
        updated = convert(starts_at)
        if updated != as_utc(starts_at):
            bind.execute(events.update().where(events.c.id == event_id).values(
                starts_at=updated.replace(tzinfo=None) if naive else updated))


def upgrade():
    _rewrite(fixed_to_eastern)


def downgrade():
    _rewrite(eastern_to_fixed)
