import re

from clubhub.extensions import db
from clubhub.models import Membership, User
from test_events import csrf, login


def recovery_from(response):
    assert response.headers["Cache-Control"] == "no-store"
    return re.search(r'id="recovery-code"[^>]*value="([^"]+)"', response.text).group(1)


def password_data(client, **overrides):
    return {"password-current_password": "test-account-password", "password-password": "new-private-password",
            "password-confirm_password": "new-private-password", "password-csrf_token": csrf(client, "/account"), **overrides}


def test_profile_updates_only_current_user_and_never_memberships(client, app):
    login(client, "member")
    assert client.post("/account", data={"name": "Updated"}).status_code == 400
    assert client.post("/account", data={"name": " ", "csrf_token": csrf(client, "/account")}).status_code == 422
    response = client.post("/account", data={"name": " Updated Name ", "role": "officer", "user_id": "2",
                                               "csrf_token": csrf(client, "/account")})
    assert response.status_code == 303
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "member"))
        assert user.name == "Updated Name"
        assert db.session.get(Membership, (1, user.id)).role == "member"
        assert db.session.scalar(db.select(User.name).where(User.username == "officer")) == "Officer"


def test_password_change_requires_current_password_and_revokes_other_sessions(client, app):
    other = app.test_client()
    login(client, "member")
    login(other, "member")
    assert client.post("/account/password").status_code == 400
    failed = client.post("/account/password", data=password_data(client, **{"password-current_password": "incorrect"}))
    assert failed.status_code == 422 and "current password is incorrect" in failed.text
    assert other.get("/").status_code == 200
    response = client.post("/account/password", data=password_data(client))
    code = recovery_from(response)
    assert response.status_code == 200 and len(code) >= 32
    assert client.get("/").status_code == 200
    assert other.get("/").status_code == 302
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "member"))
        assert user.check_password("new-private-password")
        assert not user.check_password("test-account-password")
        assert user.recovery_digest != code and user.session_version == 2


def test_recovery_codes_rotate_are_single_use_and_invalidate_sessions(client, app):
    login(client, "member")

    def generate():
        return client.post("/account/recovery-code", data={
            "recovery-current_password": "test-account-password", "recovery-csrf_token": csrf(client, "/account")})

    assert client.post("/account/recovery-code").status_code == 400
    first = recovery_from(generate())
    second = recovery_from(generate())
    assert first != second
    assert first not in client.get("/account").text and second not in client.get("/account").text
    resetter = app.test_client()

    def reset(code):
        return resetter.post("/recover", data={"username": " MEMBER ", "code": code,
            "password": "recovered-private-password", "confirm_password": "recovered-private-password",
            "csrf_token": csrf(resetter, "/recover")})

    assert reset(first).status_code == 422
    assert client.get("/").status_code == 200
    assert reset(second).status_code == 303
    assert client.get("/").status_code == 302
    assert reset(second).status_code == 422
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "member"))
        assert user.recovery_digest is None and user.check_password("recovered-private-password")


def test_new_account_recovery_and_join_link_survive_onboarding(client, app):
    page = client.get("/clubs/1/join", follow_redirects=True)
    assert page.request.path == "/login"
    assert "next=/clubs/1/join" in page.text
    path = "/register?next=/clubs/1/join"
    response = client.post(path, data={"name": "New player", "username": "new-player",
        "password": "new-player-password", "confirm_password": "new-player-password", "csrf_token": csrf(client, path)})
    assert response.status_code == 201
    assert 'href="/clubs/1/join"' in response.text
    assert len(recovery_from(response)) >= 32
    assert client.get("/clubs/1/join").status_code == 200


def test_external_next_cannot_redirect_login_or_registration(client):
    result = client.post("/login?next=https://example.com", data={"username": "member",
        "password": "test-account-password", "csrf_token": csrf(client, "/login")})
    assert result.location == "/"


def test_account_pages_and_writes_require_authentication(client):
    for path in ("/account", "/account/password", "/account/recovery-code"):
        response = client.post(path, data={"csrf_token": csrf(client, "/login")})
        assert response.status_code == 302 and response.location == "/login"
