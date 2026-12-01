from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    __table_args__ = (db.CheckConstraint("role IN ('member', 'officer')", name="valid_role"),)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class MemberInvite(db.Model):
    __tablename__ = "member_invites"
    seed = db.Column("token_digest", db.String(64), primary_key=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    # Earlier single-use invitations have no club slot.
    club_slot = db.Column(db.Integer)
    __table_args__ = (
        db.UniqueConstraint("club_slot", name="uq_member_invites_club_slot"),
        db.CheckConstraint("club_slot = 1", name="ck_member_invites_single_club"),
    )


class Event(db.Model):
    __tablename__ = "events"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    starts_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    location = db.Column(db.String(250), nullable=False)
    description = db.Column(db.Text, nullable=False)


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
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    date = db.Column(db.Date, nullable=False)
    description = db.Column(db.Text, nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id", ondelete="SET NULL"), nullable=True)
    __table_args__ = (db.CheckConstraint("amount > 0", name="positive_amount"),)
