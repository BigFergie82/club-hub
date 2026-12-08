"""Personal account settings and one-time recovery without email infrastructure."""
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, EqualTo, InputRequired, Length

from .auth import login_required, normalize_username, strip_text
from .extensions import db, limiter
from .models import User

account = Blueprint("account", __name__)


def new_recovery_code(user):
    code = token_urlsafe(24)
    user.recovery_digest = sha256(code.encode()).hexdigest()
    return code


class ProfileForm(FlaskForm):
    name = StringField("Full name", filters=[strip_text], validators=[DataRequired(), Length(max=100)])
    submit = SubmitField("Save name")


class PasswordConfirmationForm(FlaskForm):
    current_password = PasswordField("Current password", validators=[InputRequired(), Length(max=1024)])
    submit = SubmitField("Generate recovery code")


class PasswordForm(PasswordConfirmationForm):
    password = PasswordField("New password", validators=[InputRequired(), Length(min=12, max=1024)])
    confirm_password = PasswordField("Confirm new password", validators=[InputRequired(), EqualTo("password")])
    submit = SubmitField("Change password")


class RecoveryForm(FlaskForm):
    username = StringField("Username", filters=[normalize_username], validators=[DataRequired(), Length(max=80)])
    code = PasswordField("Recovery code", filters=[strip_text], validators=[InputRequired(), Length(max=100)])
    password = PasswordField("New password", validators=[InputRequired(), Length(min=12, max=1024)])
    confirm_password = PasswordField("Confirm new password", validators=[InputRequired(), EqualTo("password")])
    submit = SubmitField("Reset password")


def lock_user():
    user = db.session.scalar(db.select(User).where(User.id == g.user.id).with_for_update()
                             .execution_options(populate_existing=True))
    if user is None or user.session_version != session.get("session_version"):
        abort(401)
    return user


@account.route("/account", methods=["GET", "POST"])
@login_required
def settings():
    form = ProfileForm(obj=g.user)
    if form.validate_on_submit():
        user = lock_user()
        user.name = form.name.data
        db.session.commit()
        flash("Your name was updated.", "success")
        return redirect(url_for("account.settings"), code=303)
    return render_template("account/settings.html", form=form, password_form=PasswordForm(prefix="password-"),
                           recovery_form=PasswordConfirmationForm(prefix="recovery-")), 422 if request.method == "POST" else 200


@account.post("/account/password")
@login_required
@limiter.limit("10 per minute", key_func=lambda: str(session.get("user_id", "anonymous")))
def password():
    form = PasswordForm(prefix="password-")
    user = lock_user()
    if form.validate_on_submit():
        if user.check_password(form.current_password.data):
            user.set_password(form.password.data)
            user.session_version += 1
            # A password change also rotates the recovery code.
            code = new_recovery_code(user)
            db.session.commit()
            session["session_version"] = user.session_version
            return render_template("account/recovery_code.html", code=code, new_account=False), 200, {"Cache-Control": "no-store"}
        form.current_password.errors.append("Your current password is incorrect.")
    return render_template("account/settings.html", form=ProfileForm(obj=user), password_form=form,
                           recovery_form=PasswordConfirmationForm(prefix="recovery-")), 422


@account.post("/account/recovery-code")
@login_required
@limiter.limit("10 per minute", key_func=lambda: str(session.get("user_id", "anonymous")))
def recovery_code():
    form = PasswordConfirmationForm(prefix="recovery-")
    user = lock_user()
    if form.validate_on_submit():
        if user.check_password(form.current_password.data):
            code = new_recovery_code(user)
            db.session.commit()
            return render_template("account/recovery_code.html", code=code, new_account=False), 200, {"Cache-Control": "no-store"}
        form.current_password.errors.append("Your current password is incorrect.")
    return render_template("account/settings.html", form=ProfileForm(obj=user), password_form=PasswordForm(prefix="password-"),
                           recovery_form=form), 422


@account.route("/recover", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"], key_func=lambda: sha256(
    normalize_username(request.form.get("username")).encode()).hexdigest())
@limiter.limit("20 per hour", methods=["POST"])
def recover():
    form = RecoveryForm()
    if form.validate_on_submit():
        user = db.session.scalar(db.select(User).where(User.username == form.username.data).with_for_update()
                                 .execution_options(populate_existing=True))
        expected = user.recovery_digest if user and user.recovery_digest else "0" * 64
        valid = compare_digest(expected, sha256(form.code.data.encode()).hexdigest())
        if user and user.recovery_digest and valid:
            user.set_password(form.password.data)
            user.recovery_digest = None
            user.session_version += 1
            db.session.commit()
            session.clear()
            flash("Password reset. Sign in and generate a new recovery code in Account settings.", "success")
            return redirect(url_for("auth.login"), code=303)
        form.code.errors.append("The username or recovery code is incorrect, or the code has already been used.")
    return render_template("account/recover.html", form=form), 422 if request.method == "POST" else 200
