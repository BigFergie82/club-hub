import re
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from clubhub.extensions import db
from clubhub.models import Event, Expense, Membership, RSVP, User


def token(response):
    return re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', response.data).group(1).decode()


def sign_in(client, username="member", password="test-account-password"):
    return client.post("/login", data={
        "username": username, "password": password,
        "csrf_token": token(client.get("/login")),
    })


def test_anonymous_cannot_view_team_or_officer_data(client):
    for route, landing in (("/", "/register"), ("/officer", "/login")):
        response = client.get(route)
        assert response.status_code == 302
        assert response.location == landing


def test_login_logout_and_database_role(client, app):
    assert sign_in(client, " MEMBER ").status_code == 302
    assert b"Welcome, Member" in client.get("/").data
    assert client.get("/officer").status_code == 403
    assert client.get("/logout").status_code == 405
    assert client.post("/logout", data={"csrf_token": token(client.get("/"))}).status_code == 302
    assert client.get("/").status_code == 302
    assert sign_in(client, "officer").status_code == 302
    assert client.get("/officer").status_code == 200
    # Authorization reads the current DB role, not a role copied into the cookie.
    with app.app_context():
        officer = db.session.scalar(db.select(User).where(User.username == "officer"))
        db.session.get(Membership, (1, officer.id)).role = "member"
        db.session.commit()
    assert client.get("/officer").status_code == 403


@pytest.mark.parametrize("username", ["member", "missing-account"])
def test_invalid_login_does_not_authenticate(client, username):
    result = sign_in(client, username, "wrong-password")
    assert b"Invalid username or password" in result.data
    assert client.get("/").status_code == 302


def test_csrf_enforced_on_login_and_logout(client):
    assert client.post("/login", data={"username": "member", "password": "test-account-password"}).status_code == 400
    sign_in(client)
    assert client.post("/logout").status_code == 400
    assert client.get("/").status_code == 200


def test_passwords_are_hashed_and_deleted_users_lose_access(client, app):
    sign_in(client)
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "member"))
        assert user.password_hash != "test-account-password"
        assert user.check_password("test-account-password")
        db.session.delete(user)
        db.session.commit()
    assert client.get("/").status_code == 302


def test_unique_rsvp_and_event_deletion_preserves_expenses(app):
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "member"))
        event = Event(club_id=1, title="Practice", starts_at=datetime.now(timezone.utc), location="Field", description="Team practice")
        db.session.add(event)
        db.session.flush()
        event_id, user_id = event.id, user.id
        db.session.add_all([
            RSVP(user_id=user_id, event_id=event_id, response="attending"),
            Expense(club_id=1, amount=Decimal("12.34"), category="Travel", date=date.today(), description="Bus", event_id=event_id),
        ])
        db.session.commit()
        db.session.add(RSVP(user_id=user_id, event_id=event_id, response="unsure"))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
        db.session.delete(db.session.get(Event, event_id))
        db.session.commit()
        assert db.session.scalar(db.select(db.func.count(RSVP.id))) == 0
        expense = db.session.scalar(db.select(Expense))
        assert expense.amount == Decimal("12.34")
        assert expense.event_id is None


@pytest.mark.parametrize("model,values", [
    (Membership, {"club_id": 1, "user_id": 1, "role": "admin"}),
    (Expense, {"club_id": 1, "amount": Decimal("-1.00"), "category": "Travel", "date": date.today(), "description": "Bad amount"}),
])
def test_database_rejects_invalid_values(app, model, values):
    with app.app_context():
        db.session.add(model(**values))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_officer_summary_adds_exact_amounts(client, app):
    with app.app_context():
        db.session.add_all([Expense(club_id=1, amount=amount, category="Travel", date=date.today(), description="Cost")
                            for amount in (Decimal("0.10"), Decimal("0.20"))])
        db.session.commit()
    sign_in(client, "officer")
    assert b"0.30" in client.get("/officer").data


def test_demo_account_command_does_not_overwrite(app):
    runner = app.test_cli_runner()
    args = ["create-demo-user", "--username", "demo", "--name", "Demo", "--role", "member"]
    password = "long-demo-password\nlong-demo-password\n"
    assert runner.invoke(args=args, input=password).exit_code == 0
    assert runner.invoke(args=args, input=password).exit_code != 0
