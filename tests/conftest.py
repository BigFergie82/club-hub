import re

import pytest
from flask_migrate import upgrade

from clubhub import create_app
from clubhub.extensions import db
from clubhub.models import User


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-only-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite:///" + (tmp_path / "test.sqlite3").as_posix(),
        "SESSION_COOKIE_SECURE": False,
        "TEAM_TIMEZONE": "America/New_York",
    })
    with app.app_context():
        upgrade()
        for role in ("member", "officer"):
            user = User(email=f"{role}@clubhub.test", name=role.title(), role=role)
            user.set_password("test-password-123")
            db.session.add(user)
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


def csrf_token(client, path):
    response = client.get(path)
    match = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', response.data)
    assert match, response.data.decode()
    return match.group(1).decode()


def login(client, role="officer"):
    return client.post("/login", data={
        "csrf_token": csrf_token(client, "/login"),
        "email": f"{role}@clubhub.test",
        "password": "test-password-123",
    })


def event_data(**overrides):
    data = dict(title="Team practice", kind="practice", starts_at="2027-04-10T17:30", location="Campus field", description="Bring water and cleats.")
    data.update(overrides)
    return data
