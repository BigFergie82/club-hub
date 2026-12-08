"""Add concrete recurring event series without changing existing events."""
from alembic import op
import sqlalchemy as sa

revision = "e1a40b8c9200"
down_revision = "d9f32a7e8100"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("event_series",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubs.id"), nullable=False),
        sa.Column("frequency", sa.String(12), nullable=False),
        sa.UniqueConstraint("id", "club_id", name="uq_event_series_id_club"),
        sa.CheckConstraint("frequency IN ('daily', 'weekly', 'biweekly', 'monthly')", name="valid_frequency"),
    )
    with op.batch_alter_table("events") as batch:
        batch.add_column(sa.Column("series_id", sa.Integer()))
        batch.add_column(sa.Column("series_position", sa.Integer()))
        batch.create_foreign_key("fk_events_series_club", "event_series", ["series_id", "club_id"], ["id", "club_id"])
        batch.create_unique_constraint("uq_events_series_position", ["series_id", "series_position"])
        batch.create_check_constraint("valid_series_position", "(series_id IS NULL AND series_position IS NULL) OR "
            "(series_id IS NOT NULL AND series_position IS NOT NULL AND series_position >= 0)")
    if op.get_bind().dialect.name == "postgresql":
        op.execute('ALTER TABLE public.event_series ENABLE ROW LEVEL SECURITY')
        op.execute('REVOKE ALL ON TABLE public.event_series FROM PUBLIC')
        for role in ("anon", "authenticated"):
            op.execute(f"""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                REVOKE ALL ON TABLE public.event_series FROM "{role}";
            END IF; END $$""")


def downgrade():
    raise RuntimeError("Restore a backup to remove series metadata without losing recurrence history.")
