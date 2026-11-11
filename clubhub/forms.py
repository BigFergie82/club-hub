from flask_wtf import FlaskForm
from wtforms import DateTimeLocalField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length
from wtforms.fields.choices import SelectChoice


def strip_text(value):
    return value.strip() if value else value


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Length(max=254)], filters=[strip_text])
    password = PasswordField("Password", validators=[DataRequired(), Length(max=1024)])
    submit = SubmitField("Log in")


class EventForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=150)], filters=[strip_text])
    kind = SelectField("Event type", choices=[SelectChoice("practice", "Practice"), SelectChoice("tournament", "Tournament"), SelectChoice("meeting", "Meeting")], validators=[DataRequired()])
    starts_at = DateTimeLocalField("Date and time", format="%Y-%m-%dT%H:%M", validators=[DataRequired()])
    location = StringField("Location", validators=[DataRequired(), Length(max=200)], filters=[strip_text])
    description = TextAreaField("Description", validators=[DataRequired(), Length(max=5000)], filters=[strip_text])
    submit = SubmitField("Create event")
