"""Add one active reusable invitation slot for the single club.

Revision ID: a3e1799c7c22
Revises: 5f9428c648a1
"""
import sqlalchemy as sa
from alembic import op

revision = "a3e1799c7c22"
down_revision = "5f9428c648a1"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("member_invites") as batch:
        batch.add_column(sa.Column("club_slot", sa.Integer(), nullable=True))
        batch.create_unique_constraint("uq_member_invites_club_slot", ["club_slot"])
        batch.create_check_constraint("ck_member_invites_single_club", "club_slot = 1")


def downgrade():
    with op.batch_alter_table("member_invites") as batch:
        batch.drop_constraint("ck_member_invites_single_club", type_="check")
        batch.drop_constraint("uq_member_invites_club_slot", type_="unique")
        batch.drop_column("club_slot")
