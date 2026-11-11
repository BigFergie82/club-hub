from datetime import date, datetime
from decimal import Decimal

import pytest
from flask_migrate import downgrade, upgrade
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from clubhub import create_app
from clubhub.extensions import db
from clubhub.models import Event, Expense, RSVP, User
from conftest import csrf_token, event_data, login


def test_configuration_requires_secrets(monkeypatch):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app({"SECRET_KEY": None, "SQLALCHEMY_DATABASE_URI": "sqlite://"})


def test_anonymous_access_and_no_get_mutations(client):
    for path in ("/", "/events", "/events/new", "/events/1"):
        assert client.get(path).status_code == 302
    assert client.get("/logout").status_code == 405
    assert client.get("/register").status_code == 404
    assert client.get("/health").json == {"status": "ok"}


def test_login_logout_hashing_and_csrf(app, client):
    assert client.post("/login", data={"email": "officer@clubhub.test", "password": "test-password-123"}).status_code == 400
    response = client.post("/login", data={"csrf_token": csrf_token(client, "/login"), "email": "officer@clubhub.test", "password": "wrong"})
    assert b"Email or password is incorrect" in response.data
    assert login(client).status_code == 302
    assert b"Create event" in client.get("/").data
    assert client.post("/logout").status_code == 400
    assert client.post("/logout", data={"csrf_token": csrf_token(client, "/")}).status_code == 302
    assert client.get("/events").status_code == 302
    with app.app_context():
        user = db.session.scalar(select(User).where(User.role == "officer"))
        assert user.password_hash != "test-password-123"
        assert user.check_password("test-password-123")


def test_member_cannot_write_even_with_forged_role(app, client):
    login(client, "member")
    assert b"Create event" not in client.get("/").data
    assert client.get("/events/new").status_code == 403
    token = csrf_token(client, "/")
    assert client.post("/events/new", data={**event_data(), "csrf_token": token, "role": "officer"}).status_code == 403
    with app.app_context():
        assert db.session.scalar(select(func.count(Event.id))) == 0


@pytest.mark.parametrize("overrides", [
    {"title": "   "}, {"location": ""}, {"description": ""},
    {"kind": "other"}, {"starts_at": "invalid"}, {"title": "x" * 151},
    {"starts_at": "2027-03-14T02:30"}, {"starts_at": "2027-11-07T01:30"},
])
def test_event_validation(app, client, overrides):
    login(client)
    response = client.post("/events/new", data={**event_data(**overrides), "csrf_token": csrf_token(client, "/events/new")})
    assert response.status_code == 200
    assert b'aria-invalid="true"' in response.data
    with app.app_context():
        assert db.session.scalar(select(func.count(Event.id))) == 0


def test_event_creation_member_read_and_restart(app, client):
    login(client)
    assert client.post("/events/new", data=event_data()).status_code == 400
    response = client.post("/events/new", data={**event_data(title="<script>alert(1)</script>"), "csrf_token": csrf_token(client, "/events/new")})
    assert response.status_code == 302
    path = response.headers["Location"]
    with app.app_context():
        assert db.session.scalar(select(Event)).starts_at == datetime(2027, 4, 10, 21, 30)
        db.session.remove()
        db.engine.dispose()
    restarted = create_app(dict(app.config))
    member = restarted.test_client()
    login(member, "member")
    page = member.get(path)
    assert page.status_code == 200
    assert b"Campus field" in page.data
    assert b"&lt;script&gt;" in page.data
    assert b"<script>" not in page.data
    assert b"Team practice" not in member.get("/events").data
    assert b"Campus field" in member.get("/").data
    assert member.get("/events/999").status_code == 404
    with restarted.app_context():
        db.session.remove()
        db.engine.dispose()


def test_unique_rsvp_and_deletion_rules(app):
    with app.app_context():
        event = Event(**{**event_data(), "starts_at": datetime(2027, 4, 10, 21, 30)})
        member = db.session.scalar(select(User).where(User.role == "member"))
        db.session.add(event)
        db.session.flush()
        event_id, user_id = event.id, member.id
        db.session.add_all([
            RSVP(user_id=user_id, event_id=event_id, response="attending"),
            Expense(amount=Decimal("10.10"), category="Travel", date=date(2027, 4, 10), description="Bus", event_id=event_id),
            Expense(amount=Decimal("0.20"), category="Travel", date=date(2027, 4, 10), description="Adjustment", event_id=event_id),
        ])
        db.session.commit()
        db.session.add(RSVP(user_id=user_id, event_id=event_id, response="unsure"))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
        assert db.session.scalar(select(func.sum(Expense.amount))) == Decimal("10.30")
        # Raw deletion ensures the database enforces these rules without ORM help.
        db.session.execute(delete(Event).where(Event.id == event_id))
        db.session.commit()
        assert db.session.scalar(select(func.count(RSVP.id))) == 0
        expenses = db.session.scalars(select(Expense)).all()
        assert len(expenses) == 2
        assert all(expense.event_id is None for expense in expenses)


def test_expense_constraint_rejects_negative_amount(app):
    with app.app_context():
        db.session.add(Expense(amount=Decimal("-1.00"), category="Travel", date=date.today(), description="Invalid"))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_seed_is_repeatable_and_does_not_reset_passwords(app, monkeypatch):
    for role in ("MEMBER", "OFFICER"):
        monkeypatch.setenv(f"DEMO_{role}_EMAIL", f"demo-{role.lower()}@clubhub.test")
        monkeypatch.setenv(f"DEMO_{role}_PASSWORD", "initial-demo-password")
    runner = app.test_cli_runner()
    result = runner.invoke(args=["seed-demo"])
    assert result.exit_code == 0, result.output
    assert "Created 2" in result.output
    monkeypatch.setenv("DEMO_MEMBER_PASSWORD", "changed-demo-password")
    result = runner.invoke(args=["seed-demo"])
    assert result.exit_code == 0
    assert "Created 0" in result.output
    with app.app_context():
        member = db.session.scalar(select(User).where(User.email == "demo-member@clubhub.test"))
        assert member.check_password("initial-demo-password")


def test_seed_validates_all_accounts_before_writing(app, monkeypatch):
    monkeypatch.setenv("DEMO_OFFICER_EMAIL", "new@clubhub.test")
    monkeypatch.setenv("DEMO_OFFICER_PASSWORD", "valid-demo-password")
    monkeypatch.setenv("DEMO_MEMBER_PASSWORD", "short")
    assert app.test_cli_runner().invoke(args=["seed-demo"]).exit_code != 0
    with app.app_context():
        assert db.session.scalar(select(func.count(User.id))) == 2


def test_migration_downgrade_upgrade(app):
    with app.app_context():
        downgrade(revision="base")
        upgrade()
        assert db.session.scalar(select(func.count(User.id))) == 0
