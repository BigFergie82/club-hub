import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest

from clubhub.extensions import db
from clubhub.models import MemberInvite, User

PASSWORD = "member-password-for-tests"


def csrf(response):
    return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', response.text).group(1)


def sign_in(client, username, password="test-account-password"):
    return client.post("/login", data={
        "username": username, "password": password, "csrf_token": csrf(client.get("/login")),
    })


def issue_invite(app):
    officer = app.test_client()
    assert sign_in(officer, "officer").status_code == 302
    page = officer.get("/officer/invitations")
    assert page.status_code == 200
    assert officer.post("/officer/invitations").status_code == 400
    issued = officer.post("/officer/invitations", data={"csrf_token": csrf(page)})
    assert issued.status_code == 303
    page = officer.get(issued.location)
    assert page.headers["Cache-Control"] == "no-store"
    return re.search(r'id="issued-code"[^>]*value="([0-9]{5})"', page.text).group(1)


def signup(client, code, username="new-member", *, address="127.0.0.1", **overrides):
    return client.post("/register", data={
        "invitation": code, "name": "New Member", "username": username,
        "password": PASSWORD, "confirm_password": PASSWORD,
        "csrf_token": csrf(client.get("/register")), **overrides,
    }, environ_overrides={"REMOTE_ADDR": address})


def test_first_screen_offers_account_creation_and_sign_in(client):
    page = client.get("/", follow_redirects=True)
    assert page.request.path == "/register"
    assert "<h1>Create account</h1>" in page.text
    assert 'href="/login">Sign in</a>' in page.text
    assert 'href="/register">Create an account</a>' in client.get("/login").text


def test_officer_issues_invite_and_new_member_can_sign_in(client, app):
    code = issue_invite(app)
    with app.app_context():
        invite = db.session.scalar(db.select(MemberInvite).where(MemberInvite.club_slot == 1))
        seed = invite.seed
        assert len(seed) == 64 and seed != code

    created = signup(client, code, username=" New-Member ", role="officer")
    assert created.status_code == 302
    assert created.location == "/login"
    assert signup(client, code, username="another-member").status_code == 302
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "new-member"))
        assert user.role == "member"
        assert user.password_hash != PASSWORD
        assert user.check_password(PASSWORD)
        assert db.session.get(MemberInvite, seed) is not None

    fresh = app.test_client()
    assert sign_in(fresh, "new-member", PASSWORD).status_code == 302
    assert "Welcome, New Member" in fresh.get("/").text
    assert fresh.get("/officer/invitations").status_code == 403


def test_only_officers_can_issue_invitations(client, app):
    for method in ("GET", "POST"):
        response = client.open("/officer/invitations", method=method, data={
            "csrf_token": csrf(client.get("/login")),
        })
        assert response.location == "/login"
    sign_in(client, "member")
    assert "Invite a member" not in client.get("/").text
    response = client.post("/officer/invitations", data={"csrf_token": csrf(client.get("/"))})
    assert response.status_code == 403
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(MemberInvite)) == 0


def test_missing_invalid_or_expired_invite_cannot_create_account(client, app):
    assert client.post("/register").status_code == 400
    assert signup(client, "x" * 43).status_code == 422
    assert signup(client, "１２３４５").status_code == 422
    code = issue_invite(app)
    wrong_code = f"{(int(code) + 1) % 100_000:05d}"
    assert signup(client, wrong_code).status_code == 422
    with app.app_context():
        invite = db.session.scalar(db.select(MemberInvite).where(MemberInvite.club_slot == 1))
        invite.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.session.commit()
    assert signup(client, code).status_code == 422
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(User.id))) == 2


def test_conflicting_username_or_invalid_password_leaves_invite_usable(client, app):
    code = issue_invite(app)
    duplicate = signup(client, code, username=" MEMBER ")
    assert duplicate.status_code == 422
    assert "This username is taken" in duplicate.text
    assert signup(client, code, confirm_password="not-the-same").status_code == 422
    assert signup(client, code).status_code == 302


def test_replacing_code_invalidates_previous_code(client, app):
    first = issue_invite(app)
    second = issue_invite(app)
    assert first != second
    assert signup(client, first).status_code == 422
    assert signup(client, second).status_code == 302
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(MemberInvite)) == 1


def test_failed_code_limit_applies_across_clients(client, app):
    code = issue_invite(app)
    wrong_code = f"{(int(code) + 1) % 100_000:05d}"
    for address in ("192.0.2.1", "192.0.2.2"):
        for _ in range(12):
            assert signup(client, wrong_code, address=address).status_code == 422
    assert signup(client, code, address="192.0.2.3").status_code == 302
    assert signup(client, wrong_code, address="192.0.2.4").status_code == 422
    assert signup(client, wrong_code, address="192.0.2.5").status_code == 429


def test_postgresql_allows_concurrent_signups_with_one_code(app):
    with app.app_context():
        if db.engine.dialect.name != "postgresql":
            pytest.skip("Requires separate PostgreSQL connections")
    code = issue_invite(app)
    ready = Barrier(2, timeout=10)

    def claim(username):
        client = app.test_client()
        ready.wait()
        return signup(client, code, username).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        attempts = [workers.submit(claim, f"member-{index}") for index in (1, 2)]
        assert [attempt.result(timeout=15) for attempt in attempts] == [302, 302]
