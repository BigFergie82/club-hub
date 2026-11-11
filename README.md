# ClubHub

A club sports team management application for CSE 4095 — Agentic Programming.

ClubHub helps student athletes and team officers coordinate events, attendance, and team expenses in one place. The MVP serves one team.

## Project status

Week 1 foundation implemented locally: Flask application, session login/logout, role checks, CSRF protection, four database models, initial migration, demo-account command, dashboard, event list/details, and officer event creation. Automated tests pass on SQLite. PostgreSQL runtime checks, browser verification, and deployment remain pending. Event editing/deletion, RSVP workflows, and expense pages are not implemented; the MVP is not complete.

## MVP

- **Events:** officers create, edit, and delete practices, tournaments, and meetings; members browse upcoming events and details.
- **Attendance:** signed-in members set or change attending, unavailable, or unsure; officers view totals and participants.
- **Expenses:** officers create, edit, delete, and filter expenses; review totals by category or event.
- **Access:** prepared demonstration accounts, session login, password hashing, server-enforced member/officer roles, and CSRF protection.

Payment processing, university integrations, and automatic travel booking are outside scope. Announcements, CSV export, equipment inventory, and multiple teams are stretch goals after the MVP passes verification.

## Planned stack

Python, Flask, Jinja, HTML/CSS/JavaScript, SQLAlchemy, Flask-WTF, PostgreSQL, migration scripts, and pytest. A Python host such as Render with managed PostgreSQL is proposed; hosting remains to be confirmed.

## Team

| Member | Initial responsibility |
| --- | --- |
| Malcolm | Shared Flask structure, models, migrations, login, roles, deployment |
| Hiu | Dashboard, navigation, responsive styling, event pages/forms and integration |
| Sean | Attendance routes, relationships, RSVP controls, officer views, permission tests |
| Maximus | Expenses, forms, filters, totals, deletion tests, demonstration checklist |

## Working together

1. Clone this repository and open the folder in Codex.
2. Read `AGENTS.md`, the proposal, and the relevant backlog item.
3. Agree on shared database fields, routes, forms, and permissions before parallel implementation.
4. Create a short-lived branch, such as `feature/event-management`.
5. Open a small pull request with validation evidence; have another team member review it before merging.
6. Pull the latest main branch before starting the next task.

Keep decisions in repository documents and issues so everyone and their Codex sessions can access the same context. See [contributing](CONTRIBUTING.md).

## Project documents

- [Proposal text](docs/proposal.txt): extracted from the supplied team proposal.
- [Starter backlog](docs/BACKLOG.md): implementation tasks and acceptance checks.
- [Shared interface decisions](docs/DECISIONS.md): questions to settle before feature work.

## Local development

Use Python 3.15 (the version used for local verification) and PostgreSQL. Run these PowerShell commands from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If `.env` already exists, preserve it and update only the settings you need. Set `DATABASE_URL` to your PostgreSQL connection string and `SECRET_KEY` to a randomly generated secret, for example from:

```powershell
.venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
```

Create an empty PostgreSQL database and user using your local PostgreSQL administrator tools. The application does not create databases or database users. PostgreSQL URLs using `postgres://` or `postgresql://` are normalized to the psycopg driver. For local-only exploration without PostgreSQL, explicitly use `DATABASE_URL=sqlite:///clubhub.sqlite3`; this stores data under the ignored `instance/` directory. SQLite is a convenience for development, not a replacement for PostgreSQL verification.

Replace both demo passwords in `.env` with unique passwords of at least 12 characters, then run:

```powershell
.venv\Scripts\python -m flask --app clubhub db upgrade
.venv\Scripts\python -m flask --app clubhub seed-demo
.venv\Scripts\python -m flask --app clubhub run --host 127.0.0.1 --port 5000
```

Open http://127.0.0.1:5000. Log in using `DEMO_OFFICER_EMAIL` / `DEMO_OFFICER_PASSWORD` or `DEMO_MEMBER_EMAIL` / `DEMO_MEMBER_PASSWORD` from your local `.env`. Seeding creates missing accounts in one transaction; rerunning it does not reset passwords, change roles, or delete records. There is no public registration. Never commit `.env` or local databases.

Officers can create an event and retrieve its details; members can read the same saved event. Dashboard shows the next five upcoming events, while Events includes past events. Times are entered and displayed in `TEAM_TIMEZONE` and stored in UTC. Ambiguous or nonexistent daylight-saving times are rejected.

## Verification

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m flask --app clubhub db check
```

Tests use isolated temporary SQLite databases and real migrations with CSRF enabled. They cover authentication, authorization, required fields, daylight-saving validation, escaping, database constraints, deletion behavior, exact decimal totals, seed repeatability, and reopening the same database through a new application instance. See [verification and browser checklist](docs/VERIFICATION.md) for evidence and limitations.

## Deployment preparation

The repository includes `Procfile`, `serve.py`, and `/health` (checks database connectivity). A Python host can use:

- Build: `python -m pip install -r requirements.txt`
- Migration/release step: `python -m flask --app clubhub db upgrade`
- Start: `python serve.py` (Waitress, listens on `PORT`, default 8000)
- Environment: `DATABASE_URL`, a strong `SECRET_KEY`, `TEAM_TIMEZONE`, and `SESSION_COOKIE_SECURE=true` behind HTTPS.

Use managed PostgreSQL, run migrations once before starting the new release, and run `seed-demo` deliberately with the demo variables in the host's private environment. Do not seed on every server startup. Run only one migration process at a time. Do not expose the Flask development server publicly. `/health` checks connectivity, not whether migrations are current.

No remote resources have been created and no deployment has been claimed. Hosting/workspace selection and remote deployment are pending; this feature branch must receive another team member's review before merging. The local application does not depend on Sites hosting.
