import re
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest

from clubhub import ical
from clubhub.extensions import db
from clubhub.models import Club, Event, Membership, User


def csrf(client, path):
    return re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', client.get(path).data).group(1).decode()


def login(client, username):
    return client.post("/login", data={"csrf_token": csrf(client, "/login"),
                       "username": username, "password": "test-account-password"})


def unfold(body):
    return body.replace("\r\n ", "")


@pytest.fixture()
def events(app):
    """One upcoming and one past event in club 1, and one upcoming event in another club."""
    with app.app_context():
        other = Club(name="Other club")
        db.session.add(other)
        db.session.flush()
        start = datetime(2030, 3, 4, 18, 30, tzinfo=timezone.utc)
        rows = [
            Event(club_id=1, title="Spring match, home", starts_at=start, location="Field 2; north gate",
                  description="Bring cleats.\nArrive early."),
            Event(club_id=1, title="Old meeting", starts_at=datetime.now(timezone.utc) - timedelta(days=3),
                  location="Room 1", description="Done."),
            Event(club_id=other.id, title="Other club secret", starts_at=start, location="Elsewhere",
                  description="Not yours."),
        ]
        db.session.add_all(rows)
        db.session.commit()
        return [row.id for row in rows]


@pytest.mark.parametrize("path", ["/events/calendar.ics", "/events/1/calendar.ics"])
def test_calendar_exports_require_login(client, path):
    assert client.get(path).status_code == 302


def test_member_downloads_single_event(client, events):
    login(client, "member")
    response = client.get(f"/events/{events[0]}/calendar.ics")
    assert response.status_code == 200
    assert response.mimetype == "text/calendar"
    assert 'filename="Spring-match-home.ics"' in response.headers["Content-Disposition"]
    assert response.headers["Cache-Control"] == "private, no-store"
    raw = response.get_data(as_text=True)
    assert all(line.endswith("\r") or line == "" for line in raw.split("\n"))
    body = unfold(raw)
    assert body.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n")
    assert body.count("BEGIN:VEVENT") == 1
    assert f"UID:event-{events[0]}@localhost" in body
    assert "DTSTART:20300304T183000Z" in body
    assert "DTEND:20300304T193000Z" in body
    assert "SUMMARY:Spring match\\, home" in body
    assert "LOCATION:Field 2\\; north gate" in body
    assert "DESCRIPTION:Bring cleats.\\nArrive early." in body
    assert f"URL:http://localhost/events/{events[0]}" in body


def test_single_event_export_is_club_scoped(client, events):
    login(client, "member")
    assert client.get(f"/events/{events[2]}/calendar.ics").status_code == 404


def test_club_export_includes_only_upcoming_events_in_current_club(client, events):
    login(client, "member")
    response = client.get("/events/calendar.ics")
    assert response.status_code == 200
    body = unfold(response.get_data(as_text=True))
    assert "X-WR-CALNAME:Test club events" in body
    assert "Spring match" in body
    assert "Old meeting" not in body
    assert "Other club secret" not in body


def test_club_export_requires_active_membership(client, app, events):
    with app.app_context():
        member = db.session.scalar(db.select(User).where(User.username == "member"))
        db.session.get(Membership, (1, member.id)).active = False
        db.session.commit()
    login(client, "member")
    assert client.get("/events/calendar.ics").status_code == 302
    assert client.get(f"/events/{events[0]}/calendar.ics").status_code == 302


def test_detail_page_links_to_calendar_options(client, events):
    login(client, "member")
    page = client.get(f"/events/{events[0]}").get_data(as_text=True)
    assert f"/events/{events[0]}/calendar.ics" in page
    link = re.search(r'href="(https://calendar\.google\.com/[^"]+)"', page).group(1).replace("&amp;", "&")
    query = parse_qs(urlparse(link).query)
    assert query["action"] == ["TEMPLATE"]
    assert query["text"] == ["Spring match, home"]
    assert query["dates"] == ["20300304T183000Z/20300304T193000Z"]
    assert "Export to calendar" in client.get("/events").get_data(as_text=True)


def test_long_lines_fold_without_splitting_characters():
    line = "DESCRIPTION:" + "é" * 100
    folded = ical.fold(line)
    parts = folded.split("\r\n ")
    assert len(parts) > 1
    assert len(parts[0].encode()) <= 75
    assert all(len(part.encode()) <= 74 for part in parts[1:])
    assert "".join(parts) == line


def test_text_escaping():
    assert ical.escape_text("a\\b;c,d\r\ne") == "a\\\\b\\;c\\,d\\ne"
