"""US Eastern Time (EST/EDT) handling for event entry, display, recurrence, export and migration."""
import importlib.util
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import inspect, text

from clubhub import create_app
from clubhub.extensions import db
from clubhub.models import Event
from clubhub.timeutils import as_local, as_utc

MIGRATION = Path(__file__).resolve().parents[1] / "migrations/versions/a7c3d2e41b00_events_eastern_time.py"


def csrf(client, path):
    return re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', client.get(path).data).group(1).decode()


def login(client, username):
    return client.post("/login", data={"csrf_token": csrf(client, "/login"),
                       "username": username, "password": "test-account-password"})


def create(client, **changes):
    data = {"title": "Practice", "start_date": "2027-07-20", "start_time": "7:00 PM",
            "location": "Gym", "description": "Bring water.", **changes}
    return client.post("/events/new", data={**data, "csrf_token": csrf(client, "/events/new")})


def stored(app):
    with app.app_context():
        return [as_utc(e.starts_at) for e in db.session.scalars(db.select(Event).order_by(Event.starts_at))]


def test_summer_and_winter_times_use_the_right_offset(client, app):
    login(client, "officer")
    summer = create(client, start_date="2027-07-20")
    winter = create(client, start_date="2027-01-20")
    assert summer.status_code == winter.status_code == 302
    assert stored(app) == [datetime(2027, 1, 21, 0, 0, tzinfo=timezone.utc),
                           datetime(2027, 7, 20, 23, 0, tzinfo=timezone.utc)]
    assert "7:00 PM EDT" in client.get(summer.location).text
    assert "7:00 PM EST" in client.get(winter.location).text


def test_calendar_export_matches_typed_summer_time(client):
    login(client, "officer")
    path = create(client, start_date="2027-07-20").location
    body = client.get(path + "/calendar.ics").get_data(as_text=True)
    assert "DTSTART:20270720T230000Z" in body  # 7:00 PM EDT


def test_weekly_series_keeps_wall_clock_time_across_daylight_saving(client, app):
    login(client, "officer")
    # Clocks spring forward on 2027-03-14.
    assert create(client, start_date="2027-03-02", repeat="weekly", repeat_until="2027-03-23").status_code == 302
    starts = stored(app)
    assert [as_local(s).strftime("%m-%d %H:%M %Z") for s in starts] == [
        "03-02 19:00 EST", "03-09 19:00 EST", "03-16 19:00 EDT", "03-23 19:00 EDT"]


def test_skipped_spring_forward_time_is_rejected(client, app):
    login(client, "officer")
    response = create(client, start_date="2027-03-14", start_time="2:30 AM")
    assert response.status_code == 422
    assert "skipped when clocks spring forward" in response.text
    assert stored(app) == []


def test_repeated_fall_back_time_uses_first_occurrence(client, app):
    login(client, "officer")
    assert create(client, start_date="2027-11-07", start_time="1:30 AM").status_code == 302
    assert stored(app) == [datetime(2027, 11, 7, 5, 30, tzinfo=timezone.utc)]  # 1:30 AM EDT


def load_migration():
    spec = importlib.util.spec_from_file_location("eastern_migration", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_conversion_functions_round_trip():
    migration = load_migration()
    old_summer = datetime(2027, 7, 21, 0, 0, tzinfo=timezone.utc)  # "7 PM EST" under fixed UTC−5
    assert migration.fixed_to_eastern(old_summer) == datetime(2027, 7, 20, 23, 0, tzinfo=timezone.utc)
    assert migration.eastern_to_fixed(migration.fixed_to_eastern(old_summer)) == old_summer
    winter = datetime(2027, 1, 21, 0, 0)
    assert migration.fixed_to_eastern(winter) == as_utc(winter)


def test_migration_moves_only_daylight_saving_events(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "migration-test-secret", "SESSION_COOKIE_SECURE": False,
                      "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'tz.db').as_posix()}"})
    runner = app.test_cli_runner()
    with app.app_context():
        assert inspect(db.engine).get_table_names() == []
        result = runner.invoke(args=["db", "upgrade", "f2b51c9d0300"])
        assert result.exit_code == 0, result.output
        club_id = db.session.execute(text("SELECT min(id) FROM clubs")).scalar()
        # Saved under fixed EST: both were typed as 7:00 PM.
        db.session.execute(text("INSERT INTO events (id,club_id,title,starts_at,location,description) VALUES "
                                "(1,:c,'Summer','2027-07-21 00:00:00','Gym','x'),(2,:c,'Winter','2027-01-21 00:00:00','Gym','x')"), {"c": club_id})
        db.session.commit()
        result = runner.invoke(args=["db", "upgrade"])
        assert result.exit_code == 0, result.output
        db.session.remove()
        summer, winter = db.session.get(Event, 1), db.session.get(Event, 2)
        assert as_local(summer.starts_at).strftime("%m-%d %H:%M %Z") == "07-20 19:00 EDT"
        assert as_local(winter.starts_at).strftime("%m-%d %H:%M %Z") == "01-20 19:00 EST"
        result = runner.invoke(args=["db", "downgrade", "f2b51c9d0300"])
        assert result.exit_code == 0, result.output
        db.session.remove()
        assert as_utc(db.session.get(Event, 1).starts_at) == datetime(2027, 7, 21, 0, 0, tzinfo=timezone.utc)
        db.session.remove()
