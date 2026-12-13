import os
from datetime import timedelta

import click
from flask import Flask, g, render_template
from sqlalchemy import event
from sqlalchemy.engine import make_url
from werkzeug.middleware.proxy_fix import ProxyFix

from .extensions import csrf, db, limiter, migrate


def create_app(test_config=None):
    app = Flask(__name__)
    database_url = os.getenv("DATABASE_URL", "")
    if database_url.startswith(("postgres://", "postgresql://")):
        database_url = "postgresql+psycopg://" + database_url.split("://", 1)[1]
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=database_url,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=1024 * 1024,
        APP_ENV=os.getenv("APP_ENV", "development"),
        TRUST_PROXY=os.getenv("TRUST_PROXY", "false").lower() == "true",
        RATELIMIT_STORAGE_URI=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
        RATELIMIT_HEADERS_ENABLED=True,
    )
    if test_config:
        app.config.update(test_config)
    if not app.config["SECRET_KEY"] or not app.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("Set SECRET_KEY and DATABASE_URL before starting ClubHub.")
    url = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
    if app.config["APP_ENV"] == "production":
        if url.get_backend_name() != "postgresql":
            raise RuntimeError("Hosted ClubHub requires PostgreSQL; SQLite is only for local previews.")
        if len(app.config["SECRET_KEY"]) < 32 or not app.config["SESSION_COOKIE_SECURE"]:
            raise RuntimeError("Hosted ClubHub requires a 32+ character secret and secure session cookies.")
        if not app.testing:
            host = os.getenv("RENDER_EXTERNAL_HOSTNAME")
            if host:
                app.config["TRUSTED_HOSTS"] = [host]
    if url.get_backend_name() == "postgresql":
        options = {"pool_pre_ping": True, "pool_size": 2, "max_overflow": 2, "pool_recycle": 300}
        if app.config["APP_ENV"] == "production":
            options["connect_args"] = {"sslmode": "require", "connect_timeout": 10}
        options.update(app.config.get("SQLALCHEMY_ENGINE_OPTIONS", {}))
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = options
    if app.config["TRUST_PROXY"]:
        # Render terminates HTTPS. Trust protocol from its single reverse proxy,
        # without accepting client-controlled forwarded host or IP headers.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=0, x_proto=1, x_host=0)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)
    from . import models
    from .auth import auth, load_user
    from .views import main
    from .events import events
    from .expenses import expenses
    from .clubs import clubs
    from .account import account
    from .dues import dues
    from .timeutils import as_local

    app.register_blueprint(auth)
    app.register_blueprint(main)
    app.register_blueprint(events)
    app.register_blueprint(expenses)
    app.register_blueprint(clubs)
    app.register_blueprint(account)
    app.register_blueprint(dues)
    app.jinja_env.filters["local"] = as_local
    app.before_request(load_user)

    @app.context_processor
    def navigation_context():
        clubs = []
        if g.get("user"):
            clubs = db.session.scalars(db.select(models.Club).join(
                models.Membership, models.Membership.club_id == models.Club.id
            ).where(models.Membership.user_id == g.user.id,
                    models.Membership.active.is_(True)).order_by(models.Club.name, models.Club.id)).all()
        return {"navigation_clubs": clubs}

    def interface_error(error):
        messages = {
            400: ("This form could not be submitted", "Reload the form and try again. Your session may have expired."),
            403: ("You don’t have access to this page", "Select a club you belong to, or ask a club officer about your access."),
            404: ("This page could not be found", "The link may be out of date, or this item may belong to another club. Choose your club and try again."),
            409: ("Your workspace changed", error.description),
            429: ("Please wait before trying again", "Too many attempts were made. Wait a few minutes, then try again."),
        }
        heading, message = messages[error.code]
        return render_template("error.html", code=error.code, heading=heading, message=message), error.code

    for code in (400, 403, 404, 409, 429):
        app.register_error_handler(code, interface_error)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if app.config["APP_ENV"] == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    # SQLite is only for explicit local previews and fast tests. Enforce its FKs.
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            @event.listens_for(db.engine, "connect")
            def enable_foreign_keys(connection, _):
                connection.execute("PRAGMA foreign_keys=ON")

    @app.cli.command("create-demo-user")
    @click.option("--username", required=True)
    @click.option("--name", required=True)
    @click.option("--role", type=click.Choice(["member", "officer"]), required=True)
    @click.password_option()
    def create_demo_user(username, name, role, password):
        """Create one prepared account without storing a demo password in code."""
        username = username.strip().lower()
        name = name.strip()
        if not username or len(username) > 80 or not name or len(name) > 100:
            raise click.ClickException("Supply a username (1–80) and name (1–100 characters).")
        if len(password) < 12:
            raise click.ClickException("Use a password with at least 12 characters.")
        if db.session.scalar(db.select(models.User).where(models.User.username == username)):
            raise click.ClickException("That username already exists; no account changed.")
        user = models.User(username=username, name=name)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        club = db.session.scalar(db.select(models.Club).order_by(models.Club.id))
        if club is None:
            club = models.Club(name="Original club")
            db.session.add(club)
            db.session.flush()
        db.session.add(models.Membership(club_id=club.id, user_id=user.id, role=role))
        db.session.commit()
        click.echo(f"Created {role} account: {username}")

    @app.cli.command("bootstrap-demo")
    def bootstrap_demo():
        """Seed hosted demonstration accounts once from secret environment values."""
        if os.getenv("BOOTSTRAP_DEMO_ACCOUNTS", "false").lower() != "true":
            return
        pending = []
        for role in ("officer", "member"):
            username = role
            if db.session.scalar(db.select(models.User).where(models.User.username == username)):
                continue
            password = os.getenv(f"INITIAL_{role.upper()}_PASSWORD", "")
            if len(password) < 16 or password == "preview-only-account":
                raise click.ClickException(f"Set a unique 16+ character INITIAL_{role.upper()}_PASSWORD before first deploy.")
            user = models.User(username=username, name=f"Team {role.title()}")
            user.set_password(password)
            pending.append((user, role))
        db.session.add_all([user for user, _ in pending])
        if pending:
            db.session.flush()
            club = db.session.scalar(db.select(models.Club).order_by(models.Club.id))
            if club is None:
                club = models.Club(name="Original club")
                db.session.add(club)
                db.session.flush()
            for user, role in pending:
                db.session.add(models.Membership(club_id=club.id, user_id=user.id, role=role))
        db.session.commit()
        click.echo(f"Prepared {len(pending)} new demonstration accounts; existing accounts unchanged.")

    return app
