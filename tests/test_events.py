import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier

import pytest

from clubhub.extensions import db
from clubhub.models import Event, Expense, RSVP, User


def csrf(client, path):
    return re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', client.get(path).data).group(1).decode()


def login(client, username):
    return client.post("/login", data={"csrf_token": csrf(client, "/login"),
                       "username": username, "password": "test-account-password"})


@pytest.fixture()
def event_id(app):
    with app.app_context():
        event = Event(title="Team practice", starts_at=datetime.now(timezone.utc) + timedelta(days=7),
                      location="North field", description="Bring your equipment.")
        db.session.add(event)
        db.session.commit()
        return event.id


def event_data(**changes):
    data = {"title": "Tournament", "starts_at": "2027-01-15T18:00", "location": "Sports hall", "description": "Meet at the entrance."}
    data.update(changes)
    return data


@pytest.mark.parametrize("path", ["/events", "/events/new", "/events/1", "/events/1/attendance"])
def test_anonymous_event_pages_require_login(client, path):
    assert client.get(path).status_code == 302


def test_officer_event_workflow_and_read_only_delete_confirmation(client, app):
    login(client, "officer")
    created = client.post("/events/new", data={**event_data(), "csrf_token": csrf(client, "/events/new")})
    assert created.status_code == 302
    path = created.location
    assert b"Tournament" in client.get(path).data
    edited = client.post(path + "/edit", data={**event_data(title="Updated tournament"), "csrf_token": csrf(client, path + "/edit")})
    assert edited.status_code == 302
    assert b"Updated tournament" in client.get(path).data
    page = client.get(path + "/delete")
    assert b"Cancel and keep event" in page.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Event.id))) == 1
    removed = client.post(path + "/delete", data={"csrf_token": csrf(client, path + "/delete")})
    assert removed.status_code == 302
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("changes", [
    {"title": "   "}, {"title": "x" * 151}, {"starts_at": "not-a-date"},
    {"starts_at": "2027-02-30T18:00"}, {"location": " "}, {"description": ""},
])
def test_invalid_event_not_saved(client, app, changes):
    login(client, "officer")
    result = client.post("/events/new", data={**event_data(**changes), "csrf_token": csrf(client, "/events/new")})
    assert result.status_code == 422
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Event.id))) == 0


def test_invalid_edit_preserves_event_and_escapes_description(client, app, event_id):
    login(client, "officer")
    path = f"/events/{event_id}"
    result = client.post(path + "/edit", data={**event_data(title=" "), "csrf_token": csrf(client, path + "/edit")})
    assert result.status_code == 422
    with app.app_context():
        event = db.session.get(Event, event_id)
        assert event.title == "Team practice"
        event.description = "<script>alert('x')</script>"
        db.session.commit()
    assert b"<script>" not in client.get(path).data
    assert b"&lt;script&gt;" in client.get(path).data


def test_member_cannot_manage_events_or_read_other_attendance(client, app, event_id):
    login(client, "member")
    token = csrf(client, "/")
    for path in ("/events/new", f"/events/{event_id}/edit", f"/events/{event_id}/delete"):
        assert client.get(path).status_code == 403
        assert client.post(path, data={**event_data(), "csrf_token": token}).status_code == 403
    assert client.get(f"/events/{event_id}/attendance").status_code == 403
    assert client.get(f"/events/{event_id}").status_code == 200
    with app.app_context():
        assert db.session.get(Event, event_id).title == "Team practice"


def test_response_updates_single_record_and_ignores_forged_identity(client, app, event_id):
    login(client, "member")
    path = f"/events/{event_id}"
    with app.app_context():
        officer_id = db.session.scalar(db.select(User.id).where(User.username == "officer"))
        member_id = db.session.scalar(db.select(User.id).where(User.username == "member"))
    for response in ("attending", "unavailable", "unsure", "attending"):
        result = client.post(path + "/rsvp", data={"response": response, "user_id": officer_id, "csrf_token": csrf(client, path)})
        assert result.status_code == 302
        with app.app_context():
            responses = db.session.scalars(db.select(RSVP)).all()
            assert len(responses) == 1
            assert responses[0].user_id == member_id
            assert responses[0].response == response
        # A different browser session still reads the saved DB response.
        other = app.test_client()
        login(other, "member")
        assert f"Current response: <strong>{response.capitalize()}".encode() in other.get(path).data
    assert b"Attending" in client.get("/").data


def test_removing_response_leaves_other_users_intact(client, app, event_id):
    with app.app_context():
        users = db.session.scalars(db.select(User)).all()
        for user in users:
            db.session.add(RSVP(user_id=user.id, event_id=event_id, response="attending"))
        db.session.commit()
    login(client, "member")
    path = f"/events/{event_id}"
    for _ in range(2):
        assert client.post(path + "/rsvp/remove", data={"csrf_token": csrf(client, path)}).status_code == 302
    with app.app_context():
        remaining = db.session.scalar(db.select(RSVP))
        assert db.session.get(User, remaining.user_id).role == "officer"
        assert db.session.scalar(db.select(db.func.count(RSVP.id))) == 1


def test_concurrent_postgresql_responses_update_one_row(app, event_id):
    with app.app_context():
        if db.engine.dialect.name != "postgresql":
            pytest.skip("Requires PostgreSQL row locks and separate connections")
        member_id = db.session.scalar(db.select(User.id).where(User.username == "member"))

    path = f"/events/{event_id}"
    ready = Barrier(2, timeout=15)

    def submit(choice):
        browser = app.test_client()
        assert login(browser, "member").status_code == 302
        token = csrf(browser, path)
        ready.wait()
        return browser.post(path + "/rsvp", data={"response": choice, "csrf_token": token}).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        for choices in [("attending", "unavailable"), ("unsure", "attending")]:
            requests = [workers.submit(submit, choice) for choice in choices]
            assert [request.result(timeout=20) for request in requests] == [302, 302]
            with app.app_context():
                response = db.session.execute(db.select(RSVP)).scalar_one()
                assert (response.user_id, response.event_id) == (member_id, event_id)
                assert response.response in choices


def test_invalid_and_missing_csrf_responses_never_write(client, app, event_id):
    login(client, "member")
    path = f"/events/{event_id}"
    assert client.post(path + "/rsvp", data={"response": "attending"}).status_code == 400
    assert client.post(path + "/rsvp", data={"response": "maybe", "csrf_token": csrf(client, path)}).status_code == 400
    assert client.get(path + "/rsvp").status_code == 405
    assert client.get(path + "/rsvp/remove").status_code == 405
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(RSVP.id))) == 0


def test_officer_attendance_counts_and_names(client, app, event_id):
    login(client, "member")
    path = f"/events/{event_id}"
    client.post(path + "/rsvp", data={"response": "attending", "csrf_token": csrf(client, path)})
    login(client, "officer")
    page = client.get(path + "/attendance")
    assert page.status_code == 200
    assert b"Member" in page.data and b"Attending" in page.data
    assert b'class="total">1<' in page.data
    assert b'class="total">0<' in page.data


def test_event_delete_cascades_responses_and_preserves_costs_through_route(client, app, event_id):
    with app.app_context():
        member_id = db.session.scalar(db.select(User.id).where(User.username == "member"))
        db.session.add_all([RSVP(user_id=member_id, event_id=event_id, response="attending"),
                            Expense(event_id=event_id, amount=Decimal("10.25"), category="Travel", date=date.today(), description="Bus")])
        db.session.commit()
    login(client, "officer")
    path = f"/events/{event_id}"
    assert client.post(path + "/delete").status_code == 400
    assert client.post(path + "/delete", data={"csrf_token": csrf(client, path)}).status_code == 302
    with app.app_context():
        assert db.session.get(Event, event_id) is None
        assert db.session.scalar(db.select(db.func.count(RSVP.id))) == 0
        cost = db.session.scalar(db.select(Expense))
        assert cost.event_id is None and cost.amount == Decimal("10.25")
    assert client.post(path + "/rsvp", data={"response": "attending", "csrf_token": csrf(client, "/")}).status_code == 404


def test_upcoming_and_past_filters_and_event_pagination(client, app):
    with app.app_context():
        now = datetime.now(timezone.utc)
        for index in range(21):
            db.session.add(Event(title=f"Upcoming {index:02}", starts_at=now + timedelta(days=index + 1), location="Field", description="Practice"))
        db.session.add(Event(title="Past practice", starts_at=now - timedelta(days=1), location="Field", description="Finished"))
        db.session.commit()
    login(client, "member")
    first = client.get("/events")
    assert b"Upcoming 00" in first.data and b"Upcoming 20" not in first.data
    assert b"Past practice" not in first.data
    assert b"Upcoming 20" in client.get("/events?page=2").data
    past = client.get("/events?period=past")
    assert b"Past practice" in past.data and b"Upcoming 00" not in past.data
    assert client.get("/events?period=invalid").status_code == 400
    assert client.get("/events/999999").status_code == 404


def test_event_create_requires_csrf(client, app):
    login(client, "officer")
    assert client.post("/events/new", data=event_data()).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Event.id))) == 0


def test_display_normalizes_aware_and_naive_dates_to_utc(app):
    from clubhub.timeutils import as_utc
    eastern = timezone(timedelta(hours=-5))
    aware = datetime(2027, 1, 15, 13, 0, tzinfo=eastern)
    assert as_utc(aware).hour == 18
    assert as_utc(datetime(2027, 1, 15, 18, 0)).hour == 18
    with app.app_context():
        template = app.jinja_env.from_string("{{ (value|utc).strftime('%H:%M') }} UTC")
        assert template.render(value=aware) == "18:00 UTC"
