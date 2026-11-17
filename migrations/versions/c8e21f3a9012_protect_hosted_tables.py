"""Protect server-owned tables from Supabase client roles.

Revision ID: c8e21f3a9012
Revises: b7bf6612a563
"""
from alembic import op

revision = "c8e21f3a9012"
down_revision = "b7bf6612a563"
branch_labels = None
depends_on = None

TABLES = ("users", "events", "rsvps", "expenses", "alembic_version")


def upgrade():
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    # Flask connects as the table owner; browser clients never connect to SQL.
    for table in TABLES:
        op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public."{table}" FROM PUBLIC')
        for role in ("anon", "authenticated"):
            op.execute(f'''DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                    REVOKE ALL ON TABLE public."{table}" FROM "{role}";
                END IF;
                END $$''')


def downgrade():
    # Keep protections when rolling back application code. The previous
    # revision works as table owner and does not need browser Data API access.
    pass
