"""Add single-use member invitations.

Revision ID: 5f9428c648a1
Revises: c8e21f3a9012
"""
import sqlalchemy as sa
from alembic import op

revision = "5f9428c648a1"
down_revision = "c8e21f3a9012"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "member_invites",
        sa.Column("token_digest", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("token_digest"),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE public.member_invites ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE public.member_invites FROM PUBLIC")
        op.execute("""
            DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                    REVOKE ALL ON TABLE public.member_invites FROM anon;
                END IF;
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    REVOKE ALL ON TABLE public.member_invites FROM authenticated;
                END IF;
            END $$
        """)


def downgrade():
    op.drop_table("member_invites")
