"""Behavior behind dashboard summaries and event discovery."""
from datetime import datetime, timedelta, timezone

from clubhub.extensions import db
from clubhub.models import Club, Event, Membership, RSVP, User
from test_events import csrf, login


def test_dashboard_counts_and_response_filters_use_all_current_club_events(client, app):
    with app.app_context():
        member_id = db.session.scalar(db.select(User.id).where(User.username == "member"))
        now = datetime.now(timezone.utc)
        for index in range(8):
            event = Event(club_id=1, title=f"Practice {index}", starts_at=now + timedelta(days=index + 1),
                          location="North field", description="Practice")
            db.session.add(event)
            db.session.flush()
            if index in (0, 7):
                db.session.add(RSVP(user_id=member_id, event_id=event.id, response="attending"))
        past = Event(club_id=1, title="Past meeting", starts_at=now - timedelta(days=1),
                     location="Gym", description="Finished")
        db.session.add(past)
        other = Club(name="Other team")
        db.session.add(other)
        db.session.flush()
        db.session.add(Event(club_id=other.id, title="Hidden game", starts_at=now + timedelta(days=1),
                             location="Other field", description="Private"))
        db.session.commit()
    login(client, "member")
    dashboard = client.get("/").text
    assert '<p>Upcoming events</p><strong>8</strong>' in dashboard
    assert '<p>Awaiting your RSVP</p><strong>6</strong>' in dashboard
    assert '<p>Active club members</p><strong>2</strong>' in dashboard
    assert "Hidden game" not in dashboard and "Past meeting" not in dashboard
    pending = client.get("/events?response=pending").text
    assert "Practice 0" not in pending and "Practice 7" not in pending
    assert "Practice 1" in pending and "Hidden game" not in pending
    attending = client.get("/events?response=attending").text
    assert "Practice 0" in attending and "Practice 7" in attending
    assert "Practice 1" not in attending
    assert "Past meeting" in client.get("/events?period=past&response=pending").text
    assert client.get("/events?response=invalid").status_code == 400


def test_event_search_matches_title_or_location_and_treats_wildcards_as_text(client, app):
    with app.app_context():
        for title, location in (("Training", "North field"), ("Away game", "Gym")):
            db.session.add(Event(club_id=1, title=title, location=location,
                                 starts_at=datetime.now(timezone.utc) + timedelta(days=1), description="Details"))
        db.session.commit()
    login(client, "member")
    page = client.get("/events?q=north").text
    assert "Training" in page and "Away game" not in page
    assert "Away game" in client.get("/events?q=away").text
    assert "No matching events" in client.get("/events?q=%25").text
