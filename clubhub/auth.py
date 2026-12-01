from datetime import datetime, timedelta, timezone
from functools import wraps
from hashlib import sha256
from secrets import token_urlsafe

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from flask_wtf import FlaskForm
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, EqualTo, InputRequired, Length

from .extensions import db, limiter
from .models import MemberInvite, User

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
        DataRequired(), Length(min=43, max=43, message="Enter the code from your team officer."),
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
    submit = SubmitField("Generate invitation")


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
def register():
    if g.user is not None:
        return redirect(url_for("main.dashboard"))

    form = RegistrationForm()
    if form.validate_on_submit():
        # A conditional delete claims the code even when two clients submit it together.
        # A failed user insert rolls back the claim with the rest of the transaction.
        invite = db.session.scalar(db.delete(MemberInvite).where(
            MemberInvite.token_digest == sha256(form.invitation.data.encode()).hexdigest(),
            MemberInvite.expires_at > datetime.now(timezone.utc),
        ).returning(MemberInvite.token_digest))
        if invite is None:
            db.session.rollback()
            form.invitation.errors.append("This code is invalid, expired, or already used. Ask your officer for an invitation.")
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
    if form.validate_on_submit():
        code = token_urlsafe(32)
        db.session.add(MemberInvite(
            token_digest=sha256(code.encode()).hexdigest(),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        ))
        db.session.commit()
        return render_template("invitations.html", form=form, code=code), 201, {"Cache-Control": "no-store"}
    return render_template("invitations.html", form=form)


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
