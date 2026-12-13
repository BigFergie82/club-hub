"""Club-scoped event management, recurring schedules and attendance."""
import calendar
from datetime import date, datetime, timezone

import re

from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from wtforms import DateField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from .auth import club_required, login_required, officer_required
from .extensions import db
from . import ical
from .forms import ClubScopedForm
from .models import Club, Event, EventSeries, Membership, RSVP, User
from .recurrence import FREQUENCIES, occurrence, recurring_dates
from .timeutils import LOCAL_TZ, as_local

events = Blueprint("events", __name__, url_prefix="/events")
RESPONSES = [("attending", "Attending"), ("unavailable", "Unavailable"), ("unsure", "Unsure")]


def strip(value):
    return value.strip() if isinstance(value, str) else value


class EventForm(ClubScopedForm):
    title = StringField("Event title", filters=[strip], validators=[DataRequired(), Length(max=150)])
    start_date = DateField("Date (Eastern Time)", validators=[DataRequired()])
    start_time = StringField("Time (Eastern Time)", filters=[strip], validators=[DataRequired(), Length(max=20)])
    location = StringField("Location", filters=[strip], validators=[DataRequired(), Length(max=250)])
    description = TextAreaField("Description", filters=[strip], validators=[DataRequired(), Length(max=5000)])
    submit = SubmitField("Save event")

    def validate_start_time(self, field):
        try:
            time = datetime.strptime(field.data.upper(), "%I:%M %p").time()
        except ValueError:
            raise ValidationError("Type a time with AM or PM, such as 7:30 PM.") from None
        if self.start_date.data is not None:
            try:
                local = datetime.combine(self.start_date.data, time, LOCAL_TZ)
                self.starts_at = local.astimezone(timezone.utc)
            except OverflowError:
                raise ValidationError("Choose an earlier date or time.") from None
            if as_local(self.starts_at).replace(tzinfo=None) != local.replace(tzinfo=None):
                raise ValidationError("That time is skipped when clocks spring forward. Choose 3:00 AM or later.")


class RecurringEventForm(EventForm):
    repeat = SelectField("Repeat", choices=[SelectChoice(value, label) for value, label in FREQUENCIES], default="none")
    repeat_until = DateField("Repeat through", validators=[Optional()])

    def validate(self, extra_validators=None):
        valid = super().validate(extra_validators)
        if valid and self.repeat.data != "none":
            if self.repeat_until.data is None:
                self.repeat_until.errors.append("Choose the last date for this series.")
                return False
            try:
                self.dates = recurring_dates(as_local(self.starts_at), self.repeat.data, self.repeat_until.data)
            except ValueError as error:
                self.repeat_until.errors.append(str(error))
                return False
        return valid


class EditEventForm(EventForm):
    scope = SelectField("Apply changes to", choices=[SelectChoice("single", "Only this date")], default="single")


class DeleteEventForm(ClubScopedForm):
    scope = SelectField("Delete", choices=[SelectChoice("single", "Only this date")], default="single")


def scope_choices(form, event):
    if event.series_id:
        form.scope.choices = [SelectChoice("single", "Only this date"), SelectChoice("following", "This and following dates")]


def following_events(event):
    return db.session.scalars(db.select(Event).where(
        Event.club_id == g.club.id, Event.series_id == event.series_id,
        Event.series_position >= event.series_position,
    ).order_by(Event.series_position).with_for_update()).all()


class RSVPForm(ClubScopedForm):
    response = SelectField("Your response", choices=[SelectChoice(value, label) for value, label in RESPONSES], validators=[DataRequired()])
    submit = SubmitField("Save response")


class ConfirmForm(ClubScopedForm):
    submit = SubmitField("Confirm deletion")


def find_event(event_id, lock=False):
    query = db.select(Event).where(Event.id == event_id, Event.club_id == g.club.id)
    if lock:
        # PostgreSQL serializes RSVP writes and event deletion on the parent row.
        query = query.with_for_update()
    event = db.session.scalar(query)
    if event is None:
        abort(404)
    return event


@events.get("")
@club_required
def index():
    period = request.args.get("period", "upcoming")
    if period not in {"upcoming", "past"}:
        abort(400)
    search = request.args.get("q", "").strip()[:150]
    response_filter = request.args.get("response", "all")
    response_choices = [("all", "All responses"), ("pending", "RSVP needed"), *RESPONSES]
    if response_filter not in {value for value, _ in response_choices}:
        abort(400)
    now = datetime.now(timezone.utc)
    query = db.select(Event).where(Event.club_id == g.club.id)
    query = query.where(Event.starts_at >= now) if period == "upcoming" else query.where(Event.starts_at < now)
    if search:
        query = query.where(db.or_(Event.title.icontains(search, autoescape=True),
                                   Event.location.icontains(search, autoescape=True)))
    own_response = db.select(RSVP.id).where(RSVP.event_id == Event.id, RSVP.user_id == g.user.id)
    if response_filter == "pending":
        query = query.where(~own_response.exists())
    elif response_filter != "all":
        query = query.where(own_response.where(RSVP.response == response_filter).exists())
    query = query.order_by(Event.starts_at, Event.id) if period == "upcoming" else query.order_by(Event.starts_at.desc(), Event.id.desc())
    page = db.paginate(query, per_page=20, max_per_page=20)
    own = dict(db.session.execute(db.select(RSVP.event_id, RSVP.response).where(
        RSVP.user_id == g.user.id, RSVP.event_id.in_([event.id for event in page.items])
    )).all())
    return render_template("events/index.html", page=page, period=period, own=own, search=search,
                           response_filter=response_filter, response_choices=response_choices)


@events.route("/new", methods=["GET", "POST"])
@officer_required
def create():
    form = RecurringEventForm()
    if form.validate_on_submit():
        dates = getattr(form, "dates", [form.starts_at])
        series = None
        if form.repeat.data != "none":
            series = EventSeries(club_id=g.club.id, frequency=form.repeat.data)
            db.session.add(series)
            db.session.flush()
        created = []
        for position, starts_at in enumerate(dates):
            event = Event(club_id=g.club.id, title=form.title.data, starts_at=starts_at.astimezone(timezone.utc),
                          location=form.location.data, description=form.description.data,
                          series_id=series.id if series else None, series_position=position if series else None)
            db.session.add(event)
            created.append(event)
        db.session.commit()
        flash(f"Created {len(created)} recurring events." if series else "Event created.", "success")
        return redirect(url_for("events.detail", event_id=created[0].id))
    return render_template("events/form.html", form=form, event=None), 422 if request.method == "POST" else 200


@events.get("/<int:event_id>")
@club_required
def detail(event_id):
    event = find_event(event_id)
    own = db.session.scalar(db.select(RSVP).where(RSVP.event_id == event_id, RSVP.user_id == g.user.id))
    form = RSVPForm(response=own.response if own else "unsure")
    series = db.session.get(EventSeries, event.series_id) if event.series_id else None
    return render_template("events/detail.html", event=event, own=own, form=form, clear_form=ConfirmForm(),
                           recurrence=dict(FREQUENCIES).get(series.frequency) if series else None,
                           google_calendar=ical.google_calendar_link(event, event_url(event)))


CALENDAR_EXPORT_LIMIT = 500


def event_url(event):
    return url_for("events.detail", event_id=event.id, _external=True)


def ics_response(body, filename):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", filename).strip("-.")[:80] or "events"
    response = Response(body, mimetype="text/calendar")
    response.headers["Content-Disposition"] = f'attachment; filename="{safe}.ics"'
    response.headers["Cache-Control"] = "private, no-store"
    return response


@events.get("/<int:event_id>/calendar.ics")
@club_required
def event_calendar(event_id):
    event = find_event(event_id)
    body = ical.calendar([event], event_url, request.host.split(":")[0])
    return ics_response(body, event.title)


@events.get("/calendar.ics")
@club_required
def club_calendar():
    """Every upcoming event in the current club, for a one-time calendar import."""
    rows = db.session.scalars(db.select(Event).where(
        Event.club_id == g.club.id, Event.starts_at >= datetime.now(timezone.utc),
    ).order_by(Event.starts_at, Event.id).limit(CALENDAR_EXPORT_LIMIT)).all()
    body = ical.calendar(rows, event_url, request.host.split(":")[0], name=f"{g.club.name} events")
    return ics_response(body, f"{g.club.name} events")


@events.route("/<int:event_id>/edit", methods=["GET", "POST"])
@officer_required
def edit(event_id):
    event = find_event(event_id, lock=request.method == "POST")
    form = EditEventForm(obj=event)
    scope_choices(form, event)
    if request.method == "GET":
        local_start = as_local(event.starts_at)
        form.start_date.data = local_start.date()
        form.start_time.data = local_start.strftime("%I:%M %p").lstrip("0")
    if form.validate_on_submit():
        targets = following_events(event) if form.scope.data == "following" else [event]
        series = db.session.get(EventSeries, event.series_id) if event.series_id else None
        try:
            starts = [occurrence(as_local(form.starts_at), series.frequency, target.series_position - event.series_position).astimezone(timezone.utc)
                      for target in targets] if form.scope.data == "following" else [form.starts_at]
        except (ValueError, OverflowError):
            form.start_date.errors.append("The remaining dates exceed the supported calendar. Choose an earlier date.")
        else:
            for target, start in zip(targets, starts):
                target.title, target.starts_at = form.title.data, start.astimezone(timezone.utc)
                target.location, target.description = form.location.data, form.description.data
            db.session.commit()
            flash(f"Updated {len(targets)} events." if len(targets) > 1 else "Event updated.", "success")
            return redirect(url_for("events.detail", event_id=event.id))
    return render_template("events/form.html", form=form, event=event), 422 if request.method == "POST" else 200


@events.route("/<int:event_id>/delete", methods=["GET", "POST"])
@officer_required
def delete(event_id):
    event = find_event(event_id, lock=request.method == "POST")
    form = DeleteEventForm()
    scope_choices(form, event)
    if form.validate_on_submit():
        targets = following_events(event) if form.scope.data == "following" else [event]
        for target in targets:
            db.session.delete(target)
        db.session.commit()
        flash(f"Deleted {len(targets)} event(s). Associated expenses were preserved.", "success")
        return redirect(url_for("events.index"))
    count = db.session.scalar(db.select(db.func.count(Event.id)).where(
        Event.club_id == g.club.id, Event.series_id == event.series_id,
        Event.series_position >= event.series_position)) if event.series_id else 1
    return render_template("events/delete.html", event=event, form=form, following_count=count), 422 if request.method == "POST" else 200


@events.get("/schedule")
@login_required
def schedule():
    today = datetime.now(LOCAL_TZ).date()
    try:
        month = date.fromisoformat(request.args.get("month", today.strftime("%Y-%m")) + "-01")
        if not 2 <= month.year <= 9998:
            raise ValueError
    except ValueError:
        abort(400)
    scope = request.args.get("scope", "club")
    if scope not in {"club", "all"}:
        abort(400)
    previous = month.replace(year=month.year-1, month=12) if month.month == 1 else month.replace(month=month.month-1)
    following = month.replace(year=month.year+1, month=1) if month.month == 12 else month.replace(month=month.month+1)
    query = db.select(Event, Club.name).join(Club, Club.id == Event.club_id).join(
        Membership, Membership.club_id == Event.club_id).where(
        Membership.user_id == g.user.id, Membership.active.is_(True),
        Event.starts_at >= datetime.combine(month, datetime.min.time(), LOCAL_TZ),
        Event.starts_at < datetime.combine(following, datetime.min.time(), LOCAL_TZ))
    if scope == "club":
        query = query.where(Event.club_id == (g.club.id if g.club else -1))
    rows = db.session.execute(query.order_by(Event.starts_at, Event.id)).all()
    days = {}
    for event, club_name in rows:
        days.setdefault(as_local(event.starts_at).date(), []).append((event, club_name))
    return render_template("events/schedule.html", month=month, previous=previous, following=following,
        weeks=calendar.Calendar().monthdatescalendar(month.year, month.month), days=days, rows=rows,
        scope=scope, today=today, open_form=ConfirmForm())


@events.post("/<int:event_id>/open")
@login_required
def open_scheduled_event(event_id):
    if not ConfirmForm().validate_on_submit():
        abort(400)
    event = db.session.get(Event, event_id)
    membership = db.session.get(Membership, (event.club_id, g.user.id)) if event else None
    if not membership or not membership.active:
        abort(404)
    session["club_id"] = event.club_id
    return redirect(url_for("events.detail", event_id=event.id), code=303)


@events.post("/<int:event_id>/rsvp")
@club_required
def save_rsvp(event_id):
    event = find_event(event_id, lock=True)
    form = RSVPForm()
    if not form.validate_on_submit():
        abort(400, description="Choose attending, unavailable, or unsure.")
    # Never take the user identity from a posted form or URL parameter.
    insert = pg_insert if db.engine.dialect.name == "postgresql" else sqlite_insert
    statement = insert(RSVP).values(user_id=g.user.id, event_id=event.id, response=form.response.data)
    statement = statement.on_conflict_do_update(
        index_elements=[RSVP.user_id, RSVP.event_id], set_={"response": form.response.data}
    )
    try:
        db.session.execute(statement)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, description="The event or your account changed. Reload and try again.")
    flash("Your attendance response was saved.", "success")
    return redirect(url_for("events.detail", event_id=event_id))


@events.post("/<int:event_id>/rsvp/remove")
@club_required
def remove_rsvp(event_id):
    find_event(event_id, lock=True)
    form = ConfirmForm()
    if not form.validate_on_submit():
        abort(400)
    db.session.execute(db.delete(RSVP).where(RSVP.event_id == event_id, RSVP.user_id == g.user.id))
    db.session.commit()
    flash("Your attendance response was removed.", "success")
    return redirect(url_for("events.detail", event_id=event_id))


@events.get("/<int:event_id>/attendance")
@officer_required
def attendance(event_id):
    event = find_event(event_id)
    rows = db.session.execute(db.select(User.name, User.username, RSVP.response).join(
        RSVP, RSVP.user_id == User.id
    ).join(Membership, db.and_(Membership.user_id == User.id, Membership.club_id == g.club.id,
                              Membership.active.is_(True))).where(RSVP.event_id == event_id).order_by(User.name, User.username)).all()
    counts = {value: sum(row.response == value for row in rows) for value, _ in RESPONSES}
    return render_template("events/attendance.html", event=event, rows=rows, counts=counts, responses=RESPONSES)
