import os

import pytest
from sqlalchemy import inspect, text

from clubhub import create_app
from clubhub.auth import invitation_code
from clubhub.extensions import db
from clubhub.models import Club, Event, Expense, MemberInvite, Membership, RSVP, User


@pytest.mark.parametrize("backend", ["sqlite", "postgresql"])
def test_legacy_migration_preserves_accounts_responses_expenses_and_invites(tmp_path, backend):
    if backend == "postgresql" and not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("Requires a disposable PostgreSQL database")
    url = os.environ["TEST_DATABASE_URL"] if backend == "postgresql" else f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    app = create_app({"TESTING": True, "SECRET_KEY": "migration-test-secret",
        "SQLALCHEMY_DATABASE_URI": url, "SESSION_COOKIE_SECURE": False})
    runner = app.test_cli_runner()
    with app.app_context():
        assert inspect(db.engine).get_table_names() == [], "Migration tests require an empty disposable database"
        try:
            old = runner.invoke(args=["db", "upgrade", "a3e1799c7c22"])
            assert old.exit_code == 0, old.output
            from werkzeug.security import generate_password_hash
            password_hash = generate_password_hash("existing-private-password")
            db.session.execute(text("INSERT INTO users (id,name,username,password_hash,role) VALUES (9,'Captain','captain',:hash,'officer')"), {"hash": password_hash})
            db.session.execute(text("INSERT INTO events (id,title,starts_at,location,description) VALUES (13,'Legacy event','2027-01-01 12:00:00','Gym','Original practice')"))
            db.session.execute(text("INSERT INTO rsvps (id,user_id,event_id,response) VALUES (4,9,13,'attending')"))
            db.session.execute(text("INSERT INTO expenses (id,amount,category,date,description,event_id) VALUES (7,12.34,'Travel','2026-12-01','Original bus',13)"))
            seed = "a" * 64
            db.session.execute(text("INSERT INTO member_invites (token_digest,expires_at,club_slot) VALUES (:seed,'2030-01-01',1)"), {"seed": seed})
            db.session.commit()
            expected_invite = invitation_code(seed)
            result = runner.invoke(args=["db", "upgrade"])
            assert result.exit_code == 0, result.output
            db.session.remove()
            club = db.session.scalar(db.select(Club))
            assert club.name == "Original club"
            user = db.session.get(User, 9)
            assert user.password_hash == password_hash and user.check_password("existing-private-password")
            assert user.session_version == 1
            assert db.session.get(Membership, (club.id, 9)).role == "officer"
            assert db.session.get(Event, 13).club_id == club.id
            assert db.session.get(RSVP, 4).response == "attending"
            expense = db.session.get(Expense, 7)
            assert str(expense.amount) == "12.34" and expense.event_id == 13 and expense.club_id == club.id
            invite = db.session.get(MemberInvite, seed)
            assert invite.club_id == club.id and invitation_code(invite.seed) == expected_invite
            if backend == "sqlite":
                assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1
                assert db.session.execute(text("PRAGMA foreign_key_check")).all() == []
            else:
                assert db.session.execute(text("SELECT count(*) FROM pg_class WHERE relname IN ('clubs','memberships') AND relrowsecurity")).scalar() == 2
            check = runner.invoke(args=["db", "check"])
            assert check.exit_code == 0, check.output
        finally:
            db.session.remove()
            # Only this test's disposable, initially empty database is cleaned.
            from sqlalchemy import MetaData
            tables = MetaData()
            tables.reflect(bind=db.engine)
            tables.drop_all(bind=db.engine)
            db.engine.dispose()
