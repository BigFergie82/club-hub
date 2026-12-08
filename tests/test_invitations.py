import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest

from clubhub.extensions import db
from clubhub.models import MemberInvite, Membership, User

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


def signup(client, username="new-member", **overrides):
    return client.post("/register", data={
        "name": "New Member", "username": username, "password": PASSWORD,
        "confirm_password": PASSWORD, "csrf_token": csrf(client.get("/register")), **overrides,
    })


def join(client, code, club_id=1, address="127.0.0.1"):
    return client.post(f"/clubs/{club_id}/join", data={
        "code": code, "csrf_token": csrf(client.get(f"/clubs/{club_id}/join")),
    }, environ_overrides={"REMOTE_ADDR": address})


def test_first_screen_offers_account_creation_and_sign_in(client):
    page = client.get("/", follow_redirects=True)
    assert page.request.path == "/register"
    assert "<h1>Create account</h1>" in page.text
    assert 'href="/login">Sign in</a>' in page.text
    assert 'href="/register">Create an account</a>' in client.get("/login").text


def test_officer_issues_invite_and_new_member_can_join(client, app):
    code = issue_invite(app)
    assert signup(client, username=" New-Member ", role="officer").status_code == 201
    assert join(client, code).status_code == 303
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "new-member"))
        assert db.session.get(Membership, (1, user.id)).role == "member"
        assert user.password_hash != PASSWORD and user.check_password(PASSWORD)
        invite = db.session.scalar(db.select(MemberInvite))
        assert len(invite.seed) == 64 and invite.seed != code
    assert "Welcome, New Member" in client.get("/").text
    assert client.get("/officer/invitations").status_code == 403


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


def test_missing_invalid_or_expired_code_cannot_join(client, app):
    code = issue_invite(app)
    assert signup(client).status_code == 201
    assert client.post("/clubs/1/join").status_code == 400
    assert join(client, "x" * 43).status_code == 422
    assert join(client, "１２３４５").status_code == 422
    wrong_code = f"{(int(code) + 1) % 100_000:05d}"
    assert join(client, wrong_code).status_code == 422
    with app.app_context():
        invite = db.session.scalar(db.select(MemberInvite))
        invite.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.session.commit()
    assert join(client, code).status_code == 422
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Membership)) == 2


def test_signup_validates_username_and_password_without_membership(client, app):
    assert client.post("/register").status_code == 400
    duplicate = signup(client, username=" MEMBER ")
    assert duplicate.status_code == 422 and "This username is taken" in duplicate.text
    assert signup(client, confirm_password="not-the-same").status_code == 422
    created = signup(client)
    assert created.status_code == 201 and created.headers["Cache-Control"] == "no-store"
    assert 'id="recovery-code"' in created.text
    assert client.get("/").location == "/clubs"
    assert client.get("/events").location == "/clubs"
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Membership)) == 2


def test_replacing_code_invalidates_previous_code(client, app):
    first = issue_invite(app)
    second = issue_invite(app)
    assert first != second
    assert signup(client).status_code == 201
    assert join(client, first).status_code == 422
    assert join(client, second).status_code == 303
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(MemberInvite)) == 1


def test_failed_code_limit_applies_across_clients(client, app):
    code = issue_invite(app)
    wrong_code = f"{(int(code) + 1) % 100_000:05d}"
    assert signup(client).status_code == 201
    for address in ("192.0.2.1", "192.0.2.2"):
        for _ in range(12):
            assert join(client, wrong_code, address=address).status_code == 422
    assert join(client, wrong_code, address="192.0.2.4").status_code == 422
    assert join(client, wrong_code, address="192.0.2.5").status_code == 429


def test_postgresql_allows_concurrent_membership_join_with_one_code(app):
    with app.app_context():
        if db.engine.dialect.name != "postgresql":
            pytest.skip("Requires separate PostgreSQL connections")
    code = issue_invite(app)
    clients = []
    for index in (1, 2):
        browser = app.test_client()
        assert signup(browser, username=f"member-{index}").status_code == 201
        clients.append(browser)
    ready = Barrier(2, timeout=10)

    def claim(client):
        ready.wait()
        return join(client, code).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        attempts = [workers.submit(claim, browser) for browser in clients]
        assert [attempt.result(timeout=15) for attempt in attempts] == [303, 303]
