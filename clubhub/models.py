from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    session_version = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    recovery_digest = db.Column(db.String(64))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Club(db.Model):
    __tablename__ = "clubs"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False, default="", server_default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(timezone.utc), server_default=db.func.now())


class Membership(db.Model):
    __tablename__ = "memberships"
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id", ondelete="CASCADE"), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role = db.Column(db.String(10), nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    joined_at = db.Column(db.DateTime(timezone=True), nullable=False,
                          default=lambda: datetime.now(timezone.utc), server_default=db.func.now())
    __table_args__ = (db.CheckConstraint("role IN ('member', 'officer')", name="valid_membership_role"),)


class MemberInvite(db.Model):
    __tablename__ = "member_invites"
    seed = db.Column("token_digest", db.String(64), primary_key=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    # Earlier single-use invitations have no club slot.
    club_slot = db.Column(db.Integer)
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id", ondelete="CASCADE"), nullable=False)
    __table_args__ = (
        db.UniqueConstraint("club_id", "club_slot", name="uq_member_invites_club_slot"),
        db.CheckConstraint("club_slot = 1", name="ck_member_invites_single_club"),
    )


class EventSeries(db.Model):
    __tablename__ = "event_series"
    id = db.Column(db.Integer, primary_key=True)
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id"), nullable=False)
    frequency = db.Column(db.String(12), nullable=False)
    __table_args__ = (
        db.UniqueConstraint("id", "club_id", name="uq_event_series_id_club"),
        db.CheckConstraint("frequency IN ('daily', 'weekly', 'biweekly', 'monthly')", name="valid_frequency"),
    )


class Event(db.Model):
    __tablename__ = "events"
    id = db.Column(db.Integer, primary_key=True)
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    starts_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    location = db.Column(db.String(250), nullable=False)
    description = db.Column(db.Text, nullable=False)
    series_id = db.Column(db.Integer)
    series_position = db.Column(db.Integer)
    __table_args__ = (
        db.ForeignKeyConstraint(["series_id", "club_id"], ["event_series.id", "event_series.club_id"],
                                name="fk_events_series_club"),
        db.UniqueConstraint("series_id", "series_position", name="uq_events_series_position"),
        db.CheckConstraint("(series_id IS NULL AND series_position IS NULL) OR "
                           "(series_id IS NOT NULL AND series_position IS NOT NULL AND series_position >= 0)",
                           name="valid_series_position"),
    )


class RSVP(db.Model):
    __tablename__ = "rsvps"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    response = db.Column(db.String(12), nullable=False)
    __table_args__ = (
        db.UniqueConstraint("user_id", "event_id", name="uq_rsvps_user_event"),
        db.CheckConstraint("response IN ('attending', 'unavailable', 'unsure')", name="valid_response"),
    )


class Expense(db.Model):
    __tablename__ = "expenses"
    id = db.Column(db.Integer, primary_key=True)
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id"), nullable=False, index=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    date = db.Column(db.Date, nullable=False)
    description = db.Column(db.Text, nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id", ondelete="SET NULL"), nullable=True)
    __table_args__ = (db.CheckConstraint("amount > 0", name="positive_amount"),)


class DuesCharge(db.Model):
    __tablename__ = "dues_charges"
    id = db.Column(db.Integer, primary_key=True)
    club_id = db.Column(db.Integer, db.ForeignKey("clubs.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False, default="", server_default="")
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    currency = db.Column(db.String(3), nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())
    voided_at = db.Column(db.DateTime(timezone=True))
    void_reason = db.Column(db.String(500))
    voided_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    submission_key = db.Column(db.String(64), nullable=False, unique=True)
    __table_args__ = (
        db.UniqueConstraint("id", "club_id", name="uq_dues_charges_id_club"),
        db.CheckConstraint("amount > 0", name="positive_dues_amount"),
        db.CheckConstraint("currency IN ('USD','CAD','EUR','GBP','AUD')", name="valid_dues_currency"),
    )


class DuesAssessment(db.Model):
    __tablename__ = "dues_assessments"
    id = db.Column(db.Integer, primary_key=True)
    club_id = db.Column(db.Integer, nullable=False, index=True)
    charge_id = db.Column(db.Integer, nullable=False)
    user_id = db.Column(db.Integer, nullable=False)
    __table_args__ = (
        db.ForeignKeyConstraint(["charge_id", "club_id"], ["dues_charges.id", "dues_charges.club_id"], name="fk_dues_charge_club"),
        db.ForeignKeyConstraint(["club_id", "user_id"], ["memberships.club_id", "memberships.user_id"], name="fk_dues_member_club"),
        db.UniqueConstraint("charge_id", "user_id", name="uq_dues_charge_user"),
    )


class DuesPayment(db.Model):
    __tablename__ = "dues_payments"
    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("dues_assessments.id"), nullable=False, index=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    received_on = db.Column(db.Date, nullable=False)
    method = db.Column(db.String(20), nullable=False)
    note = db.Column(db.String(500), nullable=False, default="", server_default="")
    recorded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    recorded_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())
    submission_key = db.Column(db.String(64), nullable=False, unique=True)
    voided_at = db.Column(db.DateTime(timezone=True))
    void_reason = db.Column(db.String(500))
    voided_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    __table_args__ = (
        db.CheckConstraint("amount > 0", name="positive_payment_amount"),
        db.CheckConstraint("method IN ('cash','transfer','check','other')", name="valid_payment_method"),
    )
