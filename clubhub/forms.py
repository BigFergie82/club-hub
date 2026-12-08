from flask import g
from flask_wtf import FlaskForm
from wtforms import HiddenField


class ClubScopedForm(FlaskForm):
    """Remember the rendered club to detect a switch in another browser tab."""
    club_context = HiddenField(default=lambda: str(g.club.id) if g.club else "")
