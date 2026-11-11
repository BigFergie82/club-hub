import os

import click
from flask.cli import with_appcontext
from sqlalchemy import select

from .extensions import db
from .models import User


@click.command("seed-demo")
@with_appcontext
def seed_demo():
    """Create missing demo accounts without changing existing accounts."""
    accounts = []
    for role in ("officer", "member"):
        prefix = "DEMO_" + role.upper()
        email = os.environ.get(prefix + "_EMAIL", "").strip().lower()
        password = os.environ.get(prefix + "_PASSWORD", "")
        if not email or "@" not in email or len(email) > 254 or not 12 <= len(password) <= 1024 or password.startswith("replace-"):
            raise click.ClickException(f"Set {prefix}_EMAIL and {prefix}_PASSWORD (12-1024 characters; replace placeholders). No accounts changed.")
        accounts.append((role, email, password))
    if accounts[0][1] == accounts[1][1]:
        raise click.ClickException("Demo accounts must have different emails. No accounts changed.")
    created = 0
    with db.session.begin():
        for role, email, password in accounts:
            existing = db.session.scalar(select(User).where(User.email == email))
            if existing:
                if existing.role != role:
                    raise click.ClickException("An existing account has a conflicting role. No accounts changed.")
                continue
            user = User(name=f"Demo {role.title()}", email=email, role=role)
            user.set_password(password)
            db.session.add(user)
            created += 1
    click.echo(f"Created {created} demo account(s). Existing accounts were unchanged.")
