"""Add club dues assessments and retained manual payment records."""
from alembic import op
import sqlalchemy as sa

revision = "f2b51c9d0300"
down_revision = "e1a40b8c9200"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("dues_charges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("club_id", sa.Integer(), sa.ForeignKey("clubs.id"), nullable=False),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("amount", sa.Numeric(12,2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("voided_at", sa.DateTime(timezone=True)),
        sa.Column("void_reason", sa.String(500)),
        sa.Column("voided_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("submission_key", sa.String(64), nullable=False, unique=True),
        sa.UniqueConstraint("id", "club_id", name="uq_dues_charges_id_club"),
        sa.CheckConstraint("amount > 0", name="positive_dues_amount"),
        sa.CheckConstraint("currency IN ('USD','CAD','EUR','GBP','AUD')", name="valid_dues_currency"),
    )
    op.create_index("ix_dues_charges_club_id", "dues_charges", ["club_id"])
    op.create_table("dues_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("club_id", sa.Integer(), nullable=False),
        sa.Column("charge_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["charge_id", "club_id"], ["dues_charges.id", "dues_charges.club_id"], name="fk_dues_charge_club"),
        sa.ForeignKeyConstraint(["club_id", "user_id"], ["memberships.club_id", "memberships.user_id"], name="fk_dues_member_club"),
        sa.UniqueConstraint("charge_id", "user_id", name="uq_dues_charge_user"),
    )
    op.create_index("ix_dues_assessments_club_id", "dues_assessments", ["club_id"])
    op.create_table("dues_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("dues_assessments.id"), nullable=False),
        sa.Column("amount", sa.Numeric(12,2), nullable=False),
        sa.Column("received_on", sa.Date(), nullable=False),
        sa.Column("method", sa.String(20), nullable=False),
        sa.Column("note", sa.String(500), nullable=False, server_default=""),
        sa.Column("recorded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("submission_key", sa.String(64), nullable=False, unique=True),
        sa.Column("voided_at", sa.DateTime(timezone=True)),
        sa.Column("void_reason", sa.String(500)),
        sa.Column("voided_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.CheckConstraint("amount > 0", name="positive_payment_amount"),
        sa.CheckConstraint("method IN ('cash','transfer','check','other')", name="valid_payment_method"),
    )
    op.create_index("ix_dues_payments_assessment_id", "dues_payments", ["assessment_id"])
    if op.get_bind().dialect.name == "postgresql":
        for table in ("dues_charges", "dues_assessments", "dues_payments"):
            op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')
            op.execute(f'REVOKE ALL ON TABLE public."{table}" FROM PUBLIC')
            for role in ("anon", "authenticated"):
                op.execute(f"""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                    REVOKE ALL ON TABLE public."{table}" FROM "{role}";
                END IF; END $$""")


def downgrade():
    raise RuntimeError("Dues history must be retained. Restore a pre-migration backup to roll back.")
