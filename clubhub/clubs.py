"""Club onboarding, membership context and roster administration."""
from datetime import datetime, timezone
from hmac import compare_digest

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from flask_wtf import FlaskForm
from sqlalchemy.exc import IntegrityError
from wtforms import PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, Length, Regexp

from .auth import club_required, invitation_code, login_required, officer_required, strip_text
from .extensions import db, limiter
from .forms import ClubScopedForm
from .models import Club, MemberInvite, Membership, User
from .timeutils import as_utc

clubs = Blueprint("clubs", __name__, url_prefix="/clubs")


class ClubForm(ClubScopedForm):
    name = StringField("Club name", filters=[strip_text], validators=[DataRequired(), Length(max=100)])
    description = TextAreaField("About your club", filters=[strip_text], validators=[Length(max=2000)])
    submit = SubmitField("Create club")


class ActionForm(FlaskForm):
    submit = SubmitField("Continue")


class JoinForm(FlaskForm):
    code = PasswordField("Invitation code", filters=[strip_text], validators=[
        DataRequired(), Regexp(r"[0-9]{5}\Z", message="Enter the five-digit code from a club officer."),
    ])
    submit = SubmitField("Join club")


class MemberForm(ClubScopedForm):
    role = SelectField("Role", choices=[SelectChoice("member", "Member"), SelectChoice("officer", "Officer")])
    status = SelectField("Membership", choices=[SelectChoice("active", "Active"), SelectChoice("inactive", "Inactive")])
    submit = SubmitField("Save membership")


@clubs.get("")
@login_required
def index():
    search = request.args.get("q", "").strip()[:100]
    query = db.select(Club, Membership).join(
        Membership, Membership.club_id == Club.id
    ).where(Membership.user_id == g.user.id)
    if search:
        query = query.where(Club.name.icontains(search, autoescape=True))
    rows = db.session.execute(query.order_by(Club.name, Club.id)).all()
    return render_template("clubs/index.html", rows=rows, search=search, form=ActionForm())


@clubs.post("/<int:club_id>/switch")
@login_required
def switch(club_id):
    if not ActionForm().validate_on_submit():
        abort(400)
    membership = db.session.get(Membership, (club_id, g.user.id))
    if not membership or not membership.active:
        abort(403)
    session["club_id"] = club_id
    return redirect(url_for("main.dashboard"), code=303)


@clubs.route("/new", methods=["GET", "POST"])
@login_required
@limiter.limit("5 per hour", methods=["POST"], key_func=lambda: str(session.get("user_id", "anonymous")))
def create():
    form = ClubForm()
    if form.validate_on_submit():
        club = Club(name=form.name.data, description=form.description.data)
        db.session.add(club)
        db.session.flush()
        db.session.add(Membership(club_id=club.id, user_id=g.user.id, role="officer"))
        db.session.commit()
        session["club_id"] = club.id
        return redirect(url_for("clubs.setup"), code=303)
    return render_template("clubs/form.html", form=form, creating=True), 422 if request.method == "POST" else 200


@clubs.get("/setup")
@officer_required
def setup():
    return render_template("clubs/setup.html")


@clubs.route("/settings", methods=["GET", "POST"])
@officer_required
def settings():
    form = ClubForm(obj=g.club)
    form.submit.label.text = "Save club"
    if form.validate_on_submit():
        g.club.name, g.club.description = form.name.data, form.description.data
        db.session.commit()
        flash("Club details updated.", "success")
        return redirect(url_for("clubs.roster"), code=303)
    return render_template("clubs/form.html", form=form, creating=False), 422 if request.method == "POST" else 200


@clubs.route("/<int:club_id>/join", methods=["GET", "POST"])
@login_required
@limiter.limit("15 per minute", methods=["POST"])
@limiter.limit("25 per hour", methods=["POST"],
    key_func=lambda: f"club-invitation:{request.view_args['club_id']}",
    deduct_when=lambda response: getattr(g, "invalid_invite", False))
def join(club_id):
    # Join pages expose the club name/description, never its roster or records.
    club = db.get_or_404(Club, club_id)
    if request.method == "POST":
        club = db.session.scalar(db.select(Club).where(Club.id == club_id).with_for_update())
    member = db.session.get(Membership, (club_id, g.user.id))
    if member:
        if not member.active:
            abort(403, description="Your membership is inactive. Ask a club officer to reactivate it.")
        flash("You already belong to this club. Select it from My clubs.", "success")
        return redirect(url_for("clubs.index"))
    form = JoinForm()
    if form.validate_on_submit():
        invite = db.session.scalar(db.select(MemberInvite).where(
            MemberInvite.club_id == club_id, MemberInvite.club_slot == 1))
        if not (invite and as_utc(invite.expires_at) > datetime.now(timezone.utc)
                and compare_digest(invitation_code(invite.seed), form.code.data)):
            g.invalid_invite = True
            form.code.errors.append("This code is incorrect or expired. Ask an officer for the current code.")
        else:
            db.session.add(Membership(club_id=club_id, user_id=g.user.id, role="member"))
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                return redirect(url_for("clubs.index"), code=303)
            session["club_id"] = club_id
            flash(f"You joined {club.name}.", "success")
            return redirect(url_for("main.dashboard"), code=303)
    return render_template("clubs/join.html", club=club, form=form), 422 if request.method == "POST" else 200


@clubs.get("/roster")
@club_required
def roster():
    search = request.args.get("q", "").strip()[:100]
    status = request.args.get("status", "active")
    if status not in {"active", "inactive", "all"}:
        abort(400)
    if g.membership.role != "officer":
        status = "active"
    query = db.select(User).join(Membership, Membership.user_id == User.id).where(
        Membership.club_id == g.club.id)
    if status != "all":
        query = query.where(Membership.active.is_(status == "active"))
    if search:
        # Contains text rather than user-supplied SQL wildcard patterns.
        query = query.where(db.or_(User.name.icontains(search, autoescape=True),
                                   User.username.icontains(search, autoescape=True)))
    page = db.paginate(query.order_by(User.name, User.username), per_page=25, max_per_page=25)
    memberships = {m.user_id: m for m in db.session.scalars(db.select(Membership).where(
        Membership.club_id == g.club.id, Membership.user_id.in_([u.id for u in page.items])))}
    return render_template("clubs/roster.html", page=page, memberships=memberships, search=search, status=status)


@clubs.route("/roster/<int:user_id>", methods=["GET", "POST"])
@officer_required
def member(user_id):
    membership = db.session.get(Membership, (g.club.id, user_id))
    if membership is None:
        abort(404)
    user = db.session.get(User, user_id)
    form = MemberForm(role=membership.role, status="active" if membership.active else "inactive")
    if form.validate_on_submit():
        active = form.status.data == "active"
        if membership.active and membership.role == "officer" and (not active or form.role.data != "officer"):
            # load_user locks the club before re-reading all write permissions.
            officers = db.session.scalar(db.select(db.func.count()).select_from(Membership).where(
                Membership.club_id == g.club.id, Membership.active.is_(True), Membership.role == "officer"))
            if officers <= 1:
                form.role.errors.append("Keep at least one active officer. Promote another member first.")
            else:
                membership.role, membership.active = form.role.data, active
        else:
            membership.role, membership.active = form.role.data, active
        if not form.role.errors:
            db.session.commit()
            flash("Membership updated.", "success")
            return redirect(url_for("clubs.roster"), code=303)
    return render_template("clubs/member.html", form=form, member=user), 422 if request.method == "POST" else 200
