from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True)
    password_hash = db.Column(db.String(512), nullable=False)
    role = db.Column(db.String(16), nullable=False)
    __table_args__ = (db.CheckConstraint("role IN ('member', 'officer')", name="user_role"),)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Event(db.Model):
    __tablename__ = "events"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    kind = db.Column(db.String(16), nullable=False)
    starts_at = db.Column(db.DateTime, nullable=False, index=True)  # UTC
    location = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    rsvps = db.relationship("RSVP", back_populates="event", passive_deletes="all")
    expenses = db.relationship("Expense", back_populates="event", passive_deletes="all")
    __table_args__ = (db.CheckConstraint("kind IN ('practice', 'tournament', 'meeting')", name="event_kind"),)


class RSVP(db.Model):
    __tablename__ = "rsvps"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    response = db.Column(db.String(16), nullable=False)
    user = db.relationship("User")
    event = db.relationship("Event", back_populates="rsvps")
    __table_args__ = (
        db.UniqueConstraint("user_id", "event_id", name="uq_rsvp_user_event"),
        db.CheckConstraint("response IN ('attending', 'unavailable', 'unsure')", name="rsvp_response"),
    )


class Expense(db.Model):
    __tablename__ = "expenses"
    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    category = db.Column(db.String(60), nullable=False)
    date = db.Column(db.Date, nullable=False)
    description = db.Column(db.Text, nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id", ondelete="SET NULL"), nullable=True)
    event = db.relationship("Event", back_populates="expenses")
    __table_args__ = (db.CheckConstraint("amount > 0", name="expense_positive_amount"),)
