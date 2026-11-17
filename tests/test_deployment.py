import os
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from clubhub import create_app
from clubhub.extensions import db
from clubhub.models import User


def test_health_readiness_is_public_and_does_not_expose_errors(client):
    assert client.get("/healthz").json == {"status": "ok"}
    with patch.object(db.session, "execute", side_effect=OperationalError("secret connection details", {}, Exception("private"))):
        response = client.get("/healthz")
    assert response.status_code == 503
    assert response.json == {"status": "unavailable"}
    assert b"secret" not in response.data


def test_hosted_config_rejects_ephemeral_database():
    with pytest.raises(RuntimeError, match="requires PostgreSQL"):
        create_app({"APP_ENV": "production", "SECRET_KEY": "s" * 64, "SQLALCHEMY_DATABASE_URI": "sqlite://"})


@pytest.mark.parametrize("key,secure", [("short", True), ("s" * 64, False)])
def test_hosted_config_rejects_weak_session_settings(key, secure):
    with pytest.raises(RuntimeError, match="secure session"):
        create_app({"APP_ENV": "production", "SECRET_KEY": key, "SESSION_COOKIE_SECURE": secure,
                    "SQLALCHEMY_DATABASE_URI": "postgresql+psycopg://example:unused@localhost/test"})


def test_hosted_database_uses_tls_and_small_reconnecting_pool():
    app = create_app({"TESTING": True, "APP_ENV": "production", "SECRET_KEY": "s" * 64,
                      "SQLALCHEMY_DATABASE_URI": "postgresql+psycopg://example:unused@localhost/test"})
    options = app.config["SQLALCHEMY_ENGINE_OPTIONS"]
    assert options["pool_pre_ping"] is True
    assert options["pool_size"] == 2
    assert options["connect_args"]["sslmode"] == "require"


def test_bootstrap_is_atomic_and_does_not_reset_passwords(app, monkeypatch):
    monkeypatch.setenv("BOOTSTRAP_DEMO_ACCOUNTS", "true")
    monkeypatch.setenv("INITIAL_OFFICER_PASSWORD", "secure-officer-test-password")
    monkeypatch.setenv("INITIAL_MEMBER_PASSWORD", "short")
    with app.app_context():
        db.session.execute(db.delete(User))
        db.session.commit()
    runner = app.test_cli_runner()
    assert runner.invoke(args=["bootstrap-demo"]).exit_code != 0
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(User.id))) == 0
    monkeypatch.setenv("INITIAL_MEMBER_PASSWORD", "secure-member-test-password")
    assert runner.invoke(args=["bootstrap-demo"]).exit_code == 0
    monkeypatch.setenv("INITIAL_MEMBER_PASSWORD", "changed-secret-not-for-reset")
    assert runner.invoke(args=["bootstrap-demo"]).exit_code == 0
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "member"))
        assert user.check_password("secure-member-test-password")
        assert db.session.scalar(db.select(db.func.count(User.id))) == 2


def test_login_throttle_blocks_repeated_attempts(client):
    import re
    page = client.get("/login")
    token = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', page.data).group(1).decode()
    for _ in range(10):
        assert client.post("/login", data={"username": "member", "password": "wrong", "csrf_token": token}).status_code == 200
    assert client.post("/login", data={"username": " MEMBER ", "password": "wrong", "csrf_token": token}).status_code == 429
    assert client.get("/login").status_code == 200


def test_response_headers_reduce_browser_exposure(client):
    response = client.get("/login")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
