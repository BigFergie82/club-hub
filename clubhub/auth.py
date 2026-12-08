from datetime import datetime, timedelta, timezone
from functools import wraps
from hashlib import sha256
from hmac import compare_digest, digest
from secrets import token_hex
import re

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for
from flask_wtf import FlaskForm
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, EqualTo, InputRequired, Length

from .extensions import db, limiter
from .forms import ClubScopedForm
from .models import Club, MemberInvite, Membership, User
from .timeutils import as_utc

auth = Blueprint("auth", __name__)
_dummy_hash = generate_password_hash("unused-login-timing-placeholder")


def strip_text(value):
    return (value or "").strip()


def normalize_username(value):
    return strip_text(value).lower()


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(max=80)])
    password = PasswordField("Password", validators=[DataRequired(), Length(max=1024)])
    submit = SubmitField("Sign in")


class RegistrationForm(FlaskForm):
    name = StringField("Full name", filters=[strip_text], validators=[DataRequired(), Length(max=100)])
    username = StringField("Username", filters=[normalize_username], validators=[
        DataRequired(), Length(max=80),
    ])
    password = PasswordField("Password", validators=[InputRequired(), Length(min=12, max=1024)])
    confirm_password = PasswordField("Confirm password", validators=[
        InputRequired(), EqualTo("password", message="Passwords must match."),
    ])
    submit = SubmitField("Create account")


class IssueInviteForm(ClubScopedForm):
    submit = SubmitField("Generate code")


def invitation_code(seed):
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    signature = digest(key, b"clubhub-invitation:" + seed.encode(), "sha256")
    return f"{int.from_bytes(signature, 'big') % 100_000:05d}"


def current_invitation():
    return db.session.scalar(db.select(MemberInvite).where(
        MemberInvite.club_slot == 1, MemberInvite.club_id == g.club.id))


def load_user():
    user_id = session.get("user_id")
    g.user = db.session.get(User, user_id) if isinstance(user_id, int) else None
    if g.user and session.get("session_version") != g.user.session_version:
        session.clear()
        g.user = None
    g.club = g.membership = None
    club_id = session.get("club_id")
    if g.user and isinstance(club_id, int):
        # Serialize club writes with membership changes, then re-read authorization.
        query = db.select(Club).where(Club.id == club_id)
        if request.method == "POST" and (request.blueprint in {"events", "expenses", "dues"}
                or request.endpoint in {"clubs.member", "clubs.settings", "auth.invitations"}):
            query = query.with_for_update()
        club = db.session.scalar(query)
        membership = db.session.get(Membership, (club_id, g.user.id)) if club else None
        if membership and membership.active:
            g.club, g.membership = club, membership
    club_write = request.blueprint in {"events", "expenses", "dues"} or request.endpoint in {
        "clubs.member", "clubs.settings", "auth.invitations"}
    rendered_club = request.form.get("club_context") if request.method == "POST" and club_write else None
    if rendered_club is not None and (g.club is None or rendered_club != str(g.club.id)):
        abort(409, description="Your selected club changed in another tab. Reopen the form for the intended club.")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.path) if request.endpoint == "clubs.join" else url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def club_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.club is None:
            if request.method == "POST":
                abort(403, description="Choose an active club before making changes.")
            return redirect(url_for("clubs.index"))
        return view(*args, **kwargs)
    return wrapped


def join_destination():
    destination = request.args.get("next", "")
    return destination if re.fullmatch(r"/clubs/[0-9]+/join", destination) else None


def start_session(user):
    session.clear()
    session["user_id"] = user.id
    session["session_version"] = user.session_version
    session.permanent = True
    membership = db.session.scalar(db.select(Membership).where(
        Membership.user_id == user.id, Membership.active.is_(True)
    ).order_by(Membership.club_id))
    if membership:
        session["club_id"] = membership.club_id


def officer_required(view):
    @wraps(view)
    @club_required
    def wrapped(*args, **kwargs):
        if g.membership.role != "officer":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@auth.route("/register", methods=["GET", "POST"])
@limiter.limit("15 per minute", methods=["POST"])
def register():
    if g.user is not None:
        return redirect(url_for("main.dashboard"))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(name=form.name.data, username=form.username.data)
        user.set_password(form.password.data)
        from .account import new_recovery_code
        code = new_recovery_code(user)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            form.username.errors.append("This username is taken. Choose another.")
        else:
            start_session(user)
            return render_template("account/recovery_code.html", code=code, new_account=True, next_url=join_destination()), 201, {"Cache-Control": "no-store"}
    return render_template("register.html", form=form), 422 if request.method == "POST" else 200


@auth.route("/officer/invitations", methods=["GET", "POST"])
@officer_required
def invitations():
    form = IssueInviteForm()
    invite = current_invitation()
    if form.validate_on_submit():
        previous_code = invitation_code(invite.seed) if invite else None
        seed = token_hex(32)
        while invitation_code(seed) == previous_code:
            seed = token_hex(32)
        insert = pg_insert if db.engine.dialect.name == "postgresql" else sqlite_insert
        statement = insert(MemberInvite).values(
            seed=seed, club_slot=1, club_id=g.club.id, expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        db.session.execute(statement.on_conflict_do_update(
            index_elements=[MemberInvite.club_id, MemberInvite.club_slot],
            set_={"token_digest": statement.excluded.token_digest, "expires_at": statement.excluded.expires_at},
        ))
        db.session.commit()
        return redirect(url_for("auth.invitations"), code=303)
    code = None
    if invite and as_utc(invite.expires_at) > datetime.now(timezone.utc):
        code = invitation_code(invite.seed)
        form.submit.label.text = "Replace code"
    return render_template("invitations.html", form=form, code=code, invite=invite), 200, {"Cache-Control": "no-store"}


@auth.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"], key_func=lambda: sha256(
    normalize_username(request.form.get("username")).encode()
).hexdigest())
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(db.select(User).where(User.username == normalize_username(form.username.data)))
        valid = check_password_hash(user.password_hash if user else _dummy_hash, form.password.data)
        if user and valid:
            start_session(user)
            return redirect(join_destination() or url_for("main.dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html", form=form)


@auth.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
