# Shared interface decisions

Status: open questions; no application contracts have been finalized.

Before parallel feature work, agree on:

- Python version and dependency management; migration tool and project layout.
- User identity fields, login identifier, role representation, and demo-account seeding.
- Event datetime/timezone handling, required fields, route names, and form contracts.
- RSVP routes, response values, removal behavior, and attendance visibility.
- Expense categories, currency/precision, amount validation, filter semantics, and event association.
- Deployment host and environment configuration.

Already specified in the proposal: PostgreSQL persistence; unique RSVP per user/event; deleting an event cascades RSVPs and clears expense associations; no public registration; server role checks; hashed passwords; CSRF protection.

Record decisions below with date, decision, rationale, and affected areas.


## Foundation implementation choices — 2026-11-10

Provisional choices for teammate review before integration:

- Python 3.12+, Flask application factory (`clubhub.create_app`), Flask-Migrate/Alembic, SQLAlchemy model definitions in `clubhub/models.py`.
- User has name, normalized lowercase unique username, password hash, and member/officer role. Accounts are created by a local CLI command with a private password prompt.
- Event has title, timezone-aware `starts_at`, location, description. Store instants in UTC and display UTC explicitly until the team agrees on local-time form inputs.
- RSVP has user_id, event_id, and response; a named unique constraint prevents duplicate user/event pairs. Foreign keys cascade RSVP deletion.
- Expense has Numeric(12,2) amount, free-text category, calendar date, description, and nullable event_id with ON DELETE SET NULL. Currency and allowed categories remain open; officer summary shows no currency symbol.
- Routes currently implemented: GET/POST /login, POST /logout, GET / (signed-in dashboard), GET /officer (officer-only stored expense total). Event, RSVP, and expense form/route contracts remain to be agreed.
- Sessions are signed, HttpOnly, SameSite=Lax, and expire after eight hours. Secure cookies default on; explicit local HTTP configuration turns them off. All POST forms use CSRF protection.
- SQLite may be used explicitly for local preview/fast tests; PostgreSQL remains the application database target.


## Invite-only account creation — 2026-12-01

- Signed-out visitors at `/` start at `/register`, with a link to `/login` for existing users. Protected deep links continue to send signed-out visitors to sign-in.
- Officers can issue invitations at `/officer/invitations`. Each code expires after seven days and can create one member account. Officers share codes privately. Only the code’s digest and expiration are stored.
- Registration creates the member account and consumes the invitation in one transaction. A username conflict lets the recipient retry with the same code. The database table is accessible to the Flask connection, with Supabase client roles denied.


## Event/attendance implementation choices — 2026-11-17

These local implementation contracts are ready for teammate review:

- GET /events lists paginated upcoming events (20/page); ?period=past lists previous events. GET /events/<id> shows event details and only the current user's response.
- GET/POST /events/new and /events/<id>/edit require officer role. Required title/location/description fields are trimmed and length-limited. Date/time input is UTC; database instants and displayed times normalize to UTC.
- GET /events/<id>/delete displays confirmation; POST with a valid CSRF token deletes. Linked expenses survive with event_id cleared, and event RSVPs cascade away.
- POST /events/<id>/rsvp validates attending/unavailable/unsure and writes the signed-in user's response. Client-supplied identity is ignored. A PostgreSQL/SQLite ON CONFLICT upsert enforces one response per user/event.
- POST /events/<id>/rsvp/remove removes only the signed-in user's response; repeating it is safe. GET requests do not change RSVP records.
- GET /events/<id>/attendance is officer-only and shows counts plus names/usernames of people who responded. Nonresponders are not counted as unavailable.
- PostgreSQL writes lock the event row before RSVP changes, editing, or event deletion. Live PostgreSQL concurrency verification remains pending; SQLite route/constraint tests passed.
- Upcoming dashboard cards link to event details/RSVP controls; officers additionally see total recorded expenses.
- No model changes were required, so this update adds no schema migration. WTForms >=3.3 is now an explicit dependency for its SelectChoice API.


## Hosted demo choices — 2026-11-17

Use Supabase PostgreSQL in the confirmed UConn organization (separate club-hub project) and a Free Render Python web service in the confirmed Malcolm's workspace. Keep Flask login; no browser SQL/API access. Gunicorn runs one worker/four threads, startup applies Alembic migrations, and /healthz checks database connectivity. Hosted configuration requires PostgreSQL, a stable 32+ character secret, and secure session cookies. Supabase client roles have no table grants/policies; RLS protects server-only tables. New deployment files are prepared locally; remote source integration and public deployment remain pending. See DEPLOYMENT.md for the parallel foundation branch and connection-secret requirements.
