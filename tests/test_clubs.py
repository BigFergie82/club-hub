from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier

import pytest
from sqlalchemy.exc import IntegrityError

from clubhub.extensions import db
from clubhub.models import Club, Event, Expense, Membership, RSVP, User
from test_events import csrf, event_data, login
from test_expenses import expense_data
from test_invitations import issue_invite, join


@pytest.fixture()
def other_club(app):
    with app.app_context():
        club = Club(name="Second club", description="Independent team")
        db.session.add(club)
        db.session.flush()
        officer = db.session.scalar(db.select(User).where(User.username == "officer"))
        member = db.session.scalar(db.select(User).where(User.username == "member"))
        db.session.add_all([
            Membership(club_id=club.id, user_id=officer.id, role="member"),
            Membership(club_id=club.id, user_id=member.id, role="officer"),
        ])
        event = Event(club_id=club.id, title="Private second event", starts_at=datetime.now(timezone.utc) + timedelta(days=2),
                      location="Other gym", description="Other club only")
        db.session.add(event)
        db.session.flush()
        expense = Expense(club_id=club.id, amount=Decimal("987.65"), category="Secret category", date=date.today(),
                          description="Private second expense", event_id=event.id)
        db.session.add(expense)
        db.session.commit()
        return club.id, event.id, expense.id, officer.id, member.id


def select_club(client, club_id):
    return client.post(f"/clubs/{club_id}/switch", data={"csrf_token": csrf(client, "/clubs")})


def test_club_creation_setup_and_per_club_roles(client, app):
    login(client, "member")
    assert client.post("/clubs/new").status_code == 400
    invalid = client.post("/clubs/new", data={"name": " ", "csrf_token": csrf(client, "/clubs/new")})
    assert invalid.status_code == 422
    created = client.post("/clubs/new", data={"name": " Rugby ", "description": "Weekend team",
                                                "role": "admin", "csrf_token": csrf(client, "/clubs/new")})
    assert created.status_code == 303 and created.location == "/clubs/setup"
    assert "Rugby is ready" in client.get(created.location).text
    with app.app_context():
        club = db.session.scalar(db.select(Club).where(Club.name == "Rugby"))
        user = db.session.scalar(db.select(User).where(User.username == "member"))
        membership = db.session.get(Membership, (club.id, user.id))
        assert membership.active and membership.role == "officer"
        assert db.session.get(Membership, (1, user.id)).role == "member"
    assert client.get("/events/new").status_code == 200
    assert select_club(client, 1).status_code == 303
    assert client.get("/events/new").status_code == 403


def test_records_summaries_choices_and_writes_are_club_scoped(client, app, other_club):
    club_id, event_id, expense_id, _, _ = other_club
    login(client, "officer")
    assert "Second club" in client.get("/clubs?q=second").text
    assert "Test club</h2>" not in client.get("/clubs?q=second").text
    assert "No clubs match" in client.get("/clubs?q=%25").text
    for path in ("/", "/events", "/expenses", "/expenses/new", "/officer"):
        page = client.get(path)
        assert page.status_code == 200
        assert "Private second" not in page.text and "987.65" not in page.text
        assert "Secret category" not in page.text
    token = csrf(client, "/")
    for suffix in ("", "/edit", "/delete", "/attendance"):
        assert client.get(f"/events/{event_id}{suffix}").status_code == 404
    for suffix in ("/edit", "/delete", "/rsvp", "/rsvp/remove"):
        assert client.post(f"/events/{event_id}{suffix}", data={
            **event_data(), "response": "attending", "csrf_token": token}).status_code == 404
    for suffix in ("/edit", "/delete"):
        assert client.get(f"/expenses/{expense_id}{suffix}").status_code == 404
        assert client.post(f"/expenses/{expense_id}{suffix}", data={
            **expense_data(), "csrf_token": token}).status_code == 404
    assert client.post("/expenses/new", data={**expense_data(event_id=event_id), "csrf_token": token}).status_code == 422
    assert client.get(f"/expenses?event={event_id}").status_code == 400
    assert select_club(client, club_id).status_code == 303
    assert "Private second event" in client.get("/events").text
    assert client.get("/expenses").status_code == 403
    for path in ("/clubs/settings", "/clubs/setup", "/clubs/roster/1", "/officer/invitations"):
        assert client.get(path).status_code == 403


def test_roster_search_pagination_and_private_memberships(client, app, other_club):
    _, _, _, officer_id, member_id = other_club
    login(client, "member")
    assert "Officer" in client.get("/clubs/roster").text
    assert 'aria-label="Manage' not in client.get("/clubs/roster").text
    assert client.get(f"/clubs/roster/{officer_id}").status_code == 403
    with app.app_context():
        for index in range(26):
            user = User(name=f"Extra {index:02}", username=f"extra-{index}", password_hash="unused")
            db.session.add(user)
            db.session.flush()
            db.session.add(Membership(club_id=1, user_id=user.id, role="member", active=index != 0))
        db.session.commit()
    assert "Extra 01" in client.get("/clubs/roster?q=01").text
    assert "Extra 02" not in client.get("/clubs/roster?q=01").text
    assert "Extra 00" not in client.get("/clubs/roster?status=all").text
    login(client, "officer")
    assert "Page 1 of 2" in client.get("/clubs/roster").text
    assert "Extra 00" in client.get("/clubs/roster?status=inactive").text
    assert "No members match" in client.get("/clubs/roster?q=%25").text
    assert client.get("/clubs/roster?status=invalid").status_code == 400


def test_deactivation_revokes_existing_sessions_only_for_that_club_and_invite_cannot_bypass(client, app, other_club):
    club_id, event_id, _, _, member_id = other_club
    member = app.test_client()
    login(member, "member")
    login(client, "officer")
    code = issue_invite(app)
    path = f"/clubs/roster/{member_id}"
    assert client.post(path, data={"role": "member", "status": "inactive",
                                   "csrf_token": csrf(client, path)}).status_code == 303
    assert member.get("/events").location == "/clubs"
    assert member.post("/events/new", data={"csrf_token": csrf(member, "/clubs")}).status_code == 403
    assert member.get("/clubs/1/join").status_code == 403
    assert member.post("/clubs/1/join", data={"code": code, "csrf_token": csrf(member, "/clubs")}).status_code == 403
    assert select_club(member, 1).status_code == 403
    assert select_club(member, club_id).status_code == 303
    assert member.get(f"/events/{event_id}").status_code == 200
    assert member.get("/events/new").status_code == 200
    assert client.post(path, data={"role": "member", "status": "active",
                                   "csrf_token": csrf(client, path)}).status_code == 303
    assert select_club(member, 1).status_code == 303
    assert member.get("/events").status_code == 200


def test_last_officer_guard_promotion_and_current_role_revalidation(client, app, other_club):
    _, _, _, officer_id, member_id = other_club
    login(client, "officer")
    path = f"/clubs/roster/{officer_id}"
    for data in ({"role": "member", "status": "active"}, {"role": "officer", "status": "inactive"}):
        response = client.post(path, data={**data, "csrf_token": csrf(client, path)})
        assert response.status_code == 422 and "Keep at least one active officer" in response.text
    promote = f"/clubs/roster/{member_id}"
    assert client.post(promote, data={"role": "officer", "status": "active", "csrf_token": csrf(client, promote)}).status_code == 303
    assert client.post(path, data={"role": "member", "status": "active", "csrf_token": csrf(client, path)}).status_code == 303
    assert client.get("/events/new").status_code == 403
    with app.app_context():
        assert db.session.get(Membership, (1, member_id)).role == "officer"


def test_switch_and_management_require_membership_and_csrf(client, app, other_club):
    club_id, _, _, officer_id, member_id = other_club
    login(client, "officer")
    assert client.get(f"/clubs/{club_id}/switch").status_code == 405
    assert client.post(f"/clubs/{club_id}/switch").status_code == 400
    assert select_club(client, 99999).status_code == 403
    path = f"/clubs/roster/{member_id}"
    assert client.post(path, data={"role": "officer", "status": "inactive"}).status_code == 400
    assert client.post(path, data={"role": "admin", "status": "active", "csrf_token": csrf(client, path)}).status_code == 422
    with app.app_context():
        outsider = User(name="Outsider", username="outside", password_hash="unused")
        db.session.add(outsider)
        db.session.flush()
        outsider_id = outsider.id
        db.session.add(Membership(club_id=club_id, user_id=outsider.id, role="member"))
        db.session.commit()
    assert "Outsider" not in client.get("/clubs/roster?status=all").text
    assert client.get(f"/clubs/roster/{outsider_id}").status_code == 404


def test_duplicate_membership_database_constraint(app):
    with app.app_context():
        user_id = db.session.scalar(db.select(User.id).where(User.username == "member"))
        db.session.add(Membership(club_id=1, user_id=user_id, role="member"))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_nonmember_cannot_select_or_forge_access_to_an_existing_club(client, app, other_club):
    club_id, event_id, _, officer_id, _ = other_club
    with app.app_context():
        db.session.delete(db.session.get(Membership, (club_id, officer_id)))
        db.session.commit()
    login(client, "officer")
    token = csrf(client, "/clubs")
    assert select_club(client, club_id).status_code == 403
    with client.session_transaction() as session:
        session["club_id"] = club_id
    assert client.get("/clubs/roster").location == "/clubs"
    assert client.get(f"/events/{event_id}").location == "/clubs"
    assert client.post(f"/events/{event_id}/rsvp", data={"response": "attending", "csrf_token": token}).status_code == 403
    assert client.post("/expenses/new", data={**expense_data(), "csrf_token": token}).status_code == 403
    assert "Second club" not in client.get("/clubs").text


def test_stale_form_cannot_write_to_newly_selected_club(client, app, other_club):
    club_id, _, _, _, _ = other_club
    login(client, "member")
    # A form from club 1 must not act on club 2 after another tab switches.
    token = csrf(client, "/")
    assert select_club(client, club_id).status_code == 303
    result = client.post("/events/new", data={**event_data(), "club_context": "1", "csrf_token": token})
    assert result.status_code == 409
    assert "selected club changed" in result.text
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Event.id))) == 1


def test_concurrent_officer_demotions_leave_an_active_officer(app):
    with app.app_context():
        if db.engine.dialect.name != "postgresql":
            pytest.skip("Requires PostgreSQL row locks")
        db.session.execute(db.update(Membership).values(role="officer"))
        db.session.commit()
    ready = Barrier(2, timeout=15)

    def demote(username):
        browser = app.test_client()
        login(browser, username)
        with app.app_context():
            user_id = db.session.scalar(db.select(User.id).where(User.username == username))
        path = f"/clubs/roster/{user_id}"
        token = csrf(browser, path)
        ready.wait()
        return browser.post(path, data={"role": "member", "status": "active", "csrf_token": token}).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        attempts = [workers.submit(demote, username) for username in ("officer", "member")]
        assert sorted(attempt.result(timeout=25) for attempt in attempts) == [303, 422]
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Membership).where(
            Membership.active.is_(True), Membership.role == "officer")) == 1
