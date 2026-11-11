# Shared interface decisions

Status: foundation contracts selected on 2026-11-10 for review on `feature/flask-foundation`; remaining feature contracts below are proposed until their implementation.

Before parallel feature work, agree on:

- Python version and dependency management; migration tool and project layout.
- User identity fields, login identifier, role representation, and demo-account seeding.
- Event datetime/timezone handling, required fields, route names, and form contracts.
- RSVP routes, response values, removal behavior, and attendance visibility.
- Expense categories, currency/precision, amount validation, filter semantics, and event association.
- Deployment host and environment configuration.

Already specified in the proposal: PostgreSQL persistence; unique RSVP per user/event; deleting an event cascades RSVPs and clears expense associations; no public registration; server role checks; hashed passwords; CSRF protection.

Record decisions below with date, decision, rationale, and affected areas.

## 2026-11-10: foundation implementation

Scope communicated before code changes: Malcolm's Flask/auth/models/migrations area and a minimal slice of Hiu's navigation/event area. The foundation includes event creation/read as the first persisted browser workflow. Event editing/deletion, Sean's RSVP workflows, and Maximus's expense workflows remain separate milestones. No existing application code was present.

- Python 3.15 with pip, pinned direct requirements, app factory `clubhub.create_app`, Flask-SQLAlchemy and Flask-Migrate/Alembic. PostgreSQL is the target; explicit SQLite configuration is supported for isolated development/tests with foreign keys enabled. No silent database fallback or automatic schema creation.
- `users`: integer ID, name, lowercase unique email, Werkzeug password hash, checked role `member` or `officer`. Session login via Flask-Login; eight-hour sessions, HttpOnly and SameSite=Lax cookies, optional Secure flag for local HTTP versus hosted HTTPS. No registration. Demo seeding takes credentials from environment and never overwrites existing users.
- `events`: integer ID, title (150), kind (`practice`, `tournament`, `meeting`), UTC `starts_at`, location (200), description (5000-character form limit). All form fields required. `TEAM_TIMEZONE` defaults to America/New_York; timezone-naive database timestamps represent UTC, converted only at input/output boundaries. Reject ambiguous and nonexistent local times.
- Routes now implemented: `GET /` (up to five upcoming events), `GET /events` (all events), `GET /events/<id>`, `GET/POST /events/new` (officers), `GET/POST /login`, `POST /logout`, and public `GET /health`. Every non-health read requires authentication; event writes require an officer on the server. All state-changing forms use Flask-WTF CSRF.
- `rsvps`: unique `(user_id, event_id)`, checked response `attending`, `unavailable`, or `unsure`; event/user deletion cascades at the database level. Future RSVP writes must derive user ID from the session, never trust a form user ID. Proposed route `POST /events/<id>/rsvp` with a response value or explicit removal action; participant lists and totals are officer-only.
- `expenses`: positive Numeric(12,2), category (60), date, description, nullable event FK with `ON DELETE SET NULL`. Decimal values in application code; future forms must reject non-finite, excess-precision, out-of-range, and nonpositive amounts before persistence. Category vocabulary, currency, and filter contracts remain open for Week 3; no expense UI or currency claim yet.
- All relationships use foreign key deletion rules; no schema changes or seed operations run at application startup. Migration/release execution is explicit. Waitress is the cross-platform production entry point; hosting provider/account still unselected.

## Initial page sketch and design tokens

Palette: navy #152d50, blue #235bc4, ice #edf3fc, paper #f6f8fb, ink #20314b, muted #54647a. Segoe UI/Calibri for team-facing headings and body; left-aligned content with clear form labels. A date block is the distinguishing event element, serving schedule scanning rather than decoration. No marketing hero on authenticated pages. Mobile stacks the navigation, event actions, and two-column forms.

```text
Login:      [team identity + court motif] [email / password / log in]
Dashboard:  [brand | dashboard | events | account / log out]
            [upcoming heading                  create event (officer)]
            [month/day | title, time, place     view details]
Events:     same schedule layout, including past events
Details:    [back] [type / title] [when / where / description]
Create:     [back] [title] [type / date-time] [location] [description]
```

Design review: retained the sports-specific schedule/date emphasis, removed decorative dashboard metrics and placeholder features. RSVP and expense controls will appear when those workflows exist.
