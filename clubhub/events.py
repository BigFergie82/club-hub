"""Event management and attendance for the single-team MVP."""
from datetime import datetime, timezone

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from wtforms import DateField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Length, ValidationError

from .auth import club_required, officer_required
from .extensions import db
from .forms import ClubScopedForm
from .models import Event, Membership, RSVP, User
from .timeutils import EST, as_est

events = Blueprint("events", __name__, url_prefix="/events")
RESPONSES = [("attending", "Attending"), ("unavailable", "Unavailable"), ("unsure", "Unsure")]


def strip(value):
    return value.strip() if isinstance(value, str) else value


class EventForm(ClubScopedForm):
    title = StringField("Event title", filters=[strip], validators=[DataRequired(), Length(max=150)])
    start_date = DateField("Date (EST)", validators=[DataRequired()])
    start_time = StringField("Time (EST)", filters=[strip], validators=[DataRequired(), Length(max=20)])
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
                self.starts_at = datetime.combine(self.start_date.data, time, EST).astimezone(timezone.utc)
            except OverflowError:
                raise ValidationError("Choose an earlier date or time.") from None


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
    form = EventForm()
    if form.validate_on_submit():
        event = Event(club_id=g.club.id, title=form.title.data, starts_at=form.starts_at,
                      location=form.location.data, description=form.description.data)
        db.session.add(event)
        db.session.commit()
        flash("Event created.", "success")
        return redirect(url_for("events.detail", event_id=event.id))
    return render_template("events/form.html", form=form, event=None), 422 if request.method == "POST" else 200


@events.get("/<int:event_id>")
@club_required
def detail(event_id):
    event = find_event(event_id)
    own = db.session.scalar(db.select(RSVP).where(RSVP.event_id == event_id, RSVP.user_id == g.user.id))
    form = RSVPForm(response=own.response if own else "unsure")
    return render_template("events/detail.html", event=event, own=own, form=form, clear_form=ConfirmForm())


@events.route("/<int:event_id>/edit", methods=["GET", "POST"])
@officer_required
def edit(event_id):
    event = find_event(event_id, lock=request.method == "POST")
    form = EventForm(obj=event)
    if request.method == "GET":
        local_start = as_est(event.starts_at)
        form.start_date.data = local_start.date()
        form.start_time.data = local_start.strftime("%I:%M %p").lstrip("0")
    if form.validate_on_submit():
        event.title = form.title.data
        event.starts_at = form.starts_at
        event.location = form.location.data
        event.description = form.description.data
        db.session.commit()
        flash("Event updated.", "success")
        return redirect(url_for("events.detail", event_id=event.id))
    return render_template("events/form.html", form=form, event=event), 422 if request.method == "POST" else 200


@events.route("/<int:event_id>/delete", methods=["GET", "POST"])
@officer_required
def delete(event_id):
    event = find_event(event_id, lock=request.method == "POST")
    form = ConfirmForm()
    if form.validate_on_submit():
        db.session.delete(event)
        db.session.commit()
        flash("Event deleted. Associated expenses were preserved.", "success")
        return redirect(url_for("events.index"))
    return render_template("events/delete.html", event=event, form=form)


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
