from datetime import datetime, timedelta, timezone
from functools import wraps
from hashlib import sha256
from hmac import compare_digest, digest
from secrets import token_hex

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for
from flask_wtf import FlaskForm
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, EqualTo, InputRequired, Length, Regexp

from .extensions import db, limiter
from .models import MemberInvite, User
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
    invitation = PasswordField("Invitation code", filters=[strip_text], validators=[
        DataRequired(), Regexp(r"[0-9]{5}\Z", message="Enter the five digits from your team officer."),
    ])
    name = StringField("Full name", filters=[strip_text], validators=[DataRequired(), Length(max=100)])
    username = StringField("Username", filters=[normalize_username], validators=[
        DataRequired(), Length(max=80),
    ])
    password = PasswordField("Password", validators=[InputRequired(), Length(min=12, max=1024)])
    confirm_password = PasswordField("Confirm password", validators=[
        InputRequired(), EqualTo("password", message="Passwords must match."),
    ])
    submit = SubmitField("Create account")


class IssueInviteForm(FlaskForm):
    submit = SubmitField("Generate code")


def invitation_code(seed):
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    signature = digest(key, b"clubhub-invitation:" + seed.encode(), "sha256")
    return f"{int.from_bytes(signature, 'big') % 100_000:05d}"


def current_invitation():
    return db.session.scalar(db.select(MemberInvite).where(MemberInvite.club_slot == 1))


def load_user():
    user_id = session.get("user_id")
    g.user = db.session.get(User, user_id) if isinstance(user_id, int) else None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def officer_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user.role != "officer":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@auth.route("/register", methods=["GET", "POST"])
@limiter.limit("15 per minute", methods=["POST"])
@limiter.limit(
    "25 per hour", key_func=lambda: "club-invitation", methods=["POST"],
    deduct_when=lambda response: getattr(g, "invalid_invite", False),
)
def register():
    if g.user is not None:
        return redirect(url_for("main.dashboard"))

    form = RegistrationForm()
    if form.validate_on_submit():
        invite = current_invitation()
        if not (invite and as_utc(invite.expires_at) > datetime.now(timezone.utc)
                and compare_digest(invitation_code(invite.seed), form.invitation.data)):
            g.invalid_invite = True
            form.invitation.errors.append("This code is incorrect or expired. Ask your officer for the current code.")
        else:
            user = User(name=form.name.data, username=form.username.data, role="member")
            user.set_password(form.password.data)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                form.username.errors.append("This username is taken. Choose another.")
            else:
                flash("Account created. Sign in to join your team.", "success")
                return redirect(url_for("auth.login"))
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
            seed=seed, club_slot=1, expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        db.session.execute(statement.on_conflict_do_update(
            index_elements=[MemberInvite.club_slot],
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
            session.clear()
            session["user_id"] = user.id
            session.permanent = True
            return redirect(url_for("main.dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html", form=form)


@auth.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
