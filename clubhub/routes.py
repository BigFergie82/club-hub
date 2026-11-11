from datetime import datetime, timezone
from functools import wraps
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, current_app, flash, redirect, render_template, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf import FlaskForm
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db
from .forms import EventForm, LoginForm
from .models import Event, User

web = Blueprint("web", __name__)
DUMMY_PASSWORD_HASH = generate_password_hash("unused-password-for-timing")


def officer_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "officer":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@web.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("web.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(select(User).where(User.email == form.email.data.lower()))
        valid = check_password_hash(user.password_hash if user else DUMMY_PASSWORD_HASH, form.password.data)
        if user and valid:
            session.clear()
            login_user(user)
            session.permanent = True
            return redirect(url_for("web.dashboard"))
        form.password.errors.append("Email or password is incorrect.")
    return render_template("login.html", form=form)


@web.post("/logout")
@login_required
def logout():
    if not FlaskForm().validate_on_submit():
        abort(400)
    logout_user()
    session.clear()
    return redirect(url_for("web.login"))


@web.get("/")
@login_required
def dashboard():
    events = db.session.scalars(select(Event).where(Event.starts_at >= datetime.now(timezone.utc).replace(tzinfo=None)).order_by(Event.starts_at, Event.id).limit(5)).all()
    return render_template("events.html", events=events, dashboard=True)


@web.get("/events")
@login_required
def events():
    events = db.session.scalars(select(Event).order_by(Event.starts_at, Event.id)).all()
    return render_template("events.html", events=events, dashboard=False)


@web.get("/events/<int:event_id>")
@login_required
def event_detail(event_id):
    return render_template("event_detail.html", event=db.get_or_404(Event, event_id))


@web.route("/events/new", methods=["GET", "POST"])
@officer_required
def event_new():
    form = EventForm()
    if form.validate_on_submit():
        zone = ZoneInfo(current_app.config["TEAM_TIMEZONE"])
        local_time = form.starts_at.data.replace(tzinfo=zone)
        utc_time = local_time.astimezone(timezone.utc)
        if utc_time.astimezone(zone).replace(tzinfo=None) != form.starts_at.data:
            form.starts_at.errors.append("This time does not exist because of daylight saving time. Choose another time.")
        elif local_time.utcoffset() != local_time.replace(fold=1).utcoffset():
            form.starts_at.errors.append("This time occurs twice because of daylight saving time. Choose an unambiguous time.")
        else:
            event = Event(title=form.title.data, kind=form.kind.data, starts_at=utc_time.replace(tzinfo=None), location=form.location.data, description=form.description.data)
            db.session.add(event)
            try:
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                current_app.logger.exception("Event creation failed")
                flash("The event could not be saved. Please try again.", "error")
                return render_template("event_form.html", form=form), 503
            flash("Event created.", "success")
            return redirect(url_for("web.event_detail", event_id=event.id))
    return render_template("event_form.html", form=form)


@web.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        db.session.rollback()
        return {"status": "unavailable"}, 503
    return {"status": "ok"}
