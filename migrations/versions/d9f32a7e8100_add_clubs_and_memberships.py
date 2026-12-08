"""Separate accounts from club membership and preserve the original team.

Revision ID: d9f32a7e8100
Revises: a3e1799c7c22
"""
from alembic import op
import sqlalchemy as sa

revision = "d9f32a7e8100"
down_revision = "a3e1799c7c22"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    op.create_table("clubs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table("memberships",
        sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("role IN ('member', 'officer')", name="valid_membership_role"),
    )
    clubs = sa.table("clubs", sa.column("id", sa.Integer()), sa.column("name", sa.String()),
                     sa.column("description", sa.Text()))
    legacy_id = connection.execute(clubs.insert().values(
        name="Original club", description="Your existing team. An officer can rename this club in club settings."
    ).returning(clubs.c.id)).scalar_one()
    connection.execute(sa.text("""INSERT INTO memberships (club_id, user_id, role)
        SELECT :club_id, id, role FROM users"""), {"club_id": legacy_id})
    for table in ("events", "expenses", "member_invites"):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("club_id", sa.Integer(), nullable=True))
        connection.execute(sa.text(f"UPDATE {table} SET club_id = :club_id"), {"club_id": legacy_id})
        with op.batch_alter_table(table) as batch:
            batch.alter_column("club_id", existing_type=sa.Integer(), nullable=False)
            batch.create_foreign_key(f"fk_{table}_club_id_clubs", "clubs", ["club_id"], ["id"],
                                     ondelete="CASCADE" if table == "member_invites" else None)
            if table == "member_invites":
                batch.drop_constraint("uq_member_invites_club_slot", type_="unique")
                batch.create_unique_constraint("uq_member_invites_club_slot", ["club_id", "club_slot"])
            else:
                batch.create_index(f"ix_{table}_club_id", ["club_id"])
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("session_version", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("recovery_digest", sa.String(64)))
        batch.drop_constraint("valid_role", type_="check")
        batch.drop_column("role")
    if connection.dialect.name == "postgresql":
        for table in ("clubs", "memberships"):
            op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')
            op.execute(f'REVOKE ALL ON TABLE public."{table}" FROM PUBLIC')
            for role in ("anon", "authenticated"):
                op.execute(f"""DO $$ BEGIN
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                        REVOKE ALL ON TABLE public."{table}" FROM "{role}";
                    END IF;
                END $$""")


def downgrade():
    raise RuntimeError("Multi-club data cannot be safely collapsed. Restore the pre-migration backup to roll back.")
