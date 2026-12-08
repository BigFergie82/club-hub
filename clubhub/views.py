from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from flask import Blueprint, g, redirect, render_template, url_for

from .auth import officer_required
from .extensions import db
from .models import Event, Expense, RSVP

main = Blueprint("main", __name__)


@main.get("/healthz")
def health():
    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        db.session.rollback()
        return {"status": "unavailable"}, 503
    return {"status": "ok"}


@main.get("/")
def dashboard():
    if g.user is None:
        return redirect(url_for("auth.register"))

    if g.club is None:
        return redirect(url_for("clubs.index"))

    events = db.session.scalars(db.select(Event).where(
        Event.starts_at >= datetime.now(timezone.utc), Event.club_id == g.club.id
    ).order_by(Event.starts_at).limit(10)).all()
    own = dict(db.session.execute(db.select(RSVP.event_id, RSVP.response).where(
        RSVP.user_id == g.user.id, RSVP.event_id.in_([event.id for event in events])
    )).all())
    total = None
    if g.membership.role == "officer":
        total = db.session.scalar(db.select(db.func.sum(Expense.amount)).where(Expense.club_id == g.club.id)) or Decimal("0.00")
    return render_template("dashboard.html", events=events, own=own, total=total)


@main.get("/officer")
@officer_required
def officer_summary():
    total = db.session.scalar(db.select(db.func.sum(Expense.amount)).where(Expense.club_id == g.club.id)) or Decimal("0.00")
    return render_template("officer.html", total=total)
