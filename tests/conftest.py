import os

import pytest

from clubhub import create_app
from clubhub.extensions import db
from clubhub.models import User


@pytest.fixture()
def app():
    app = create_app({
        "TESTING": True, "SECRET_KEY": "test-only-key",
        "SQLALCHEMY_DATABASE_URI": os.getenv("TEST_DATABASE_URL", "sqlite://"),
        "SESSION_COOKIE_SECURE": False,
    })
    with app.app_context():
        # A supplied TEST_DATABASE_URL must identify an empty, disposable database.
        db.create_all()
        for role in ("member", "officer"):
            user = User(username=role, name=role.title(), role=role)
            user.set_password("test-account-password")
            db.session.add(user)
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()
