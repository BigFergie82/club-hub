# ClubHub

A club sports team management application for CSE 4095 — Agentic Programming.

ClubHub helps student athletes and team officers coordinate events, attendance, and team expenses in one place. The MVP serves one team.

## Project status

The foundation, event management, and attendance workflows are on `main` and deployed to [ClubHub](https://club-hub-csjc.onrender.com). The [expense pull request](https://github.com/BigFergie82/club-hub/pull/2) adds officer expense recording, editing, deletion, filtering, and totals. It awaits teammate review and final hosted verification.

## MVP

- **Events:** officers create, edit, and delete practices, tournaments, and meetings; members browse upcoming events and details.
- **Attendance:** signed-in members set or change attending, unavailable, or unsure; officers view totals and participants.
- **Expenses:** officers create, edit, delete, and filter expenses; review totals by category or event.
- **Access:** invite-only member account creation, prepared demonstration accounts, session login, password hashing, server-enforced member/officer roles, and CSRF protection.

Payment processing, university integrations, and automatic travel booking are outside scope. Announcements, CSV export, equipment inventory, and multiple teams are stretch goals after the MVP passes verification.

## Planned stack

Python, Flask, Jinja, HTML/CSS/JavaScript, SQLAlchemy, Flask-WTF, PostgreSQL, migration scripts, and pytest. The chosen hosted-demo setup is Render for Flask and Supabase for PostgreSQL; see docs/DEPLOYMENT.md.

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

Requires Python 3.12+ and a PostgreSQL database you can create tables in.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
```

Edit `.env`: generate your own `SECRET_KEY` and set `DATABASE_URL` to your local PostgreSQL connection. Flask loads this file through python-dotenv. Keep `SESSION_COOKIE_SECURE=false` for local HTTP only; use `true` on production HTTPS.

```sh
flask --app clubhub db upgrade
flask --app clubhub create-demo-user --username officer --name "Team Officer" --role officer
flask --app clubhub create-demo-user --username member --name "Team Member" --role member
flask --app clubhub run
```

Each account command privately prompts for a password (12+ characters) and confirms it. Existing accounts retain their original passwords. Open the local URL printed by Flask. The first screen offers invite-only account creation and a sign-in link for existing accounts.

To invite someone, sign in as an officer and select **Invite a member** from the dashboard. Generate the club’s five-digit code and share it privately. Multiple new members can use the same code on **Create account**. The club has one active code at a time. Officers can revisit the page to see it or replace it. The code expires after seven days.

```sh
python -m pytest -q
```

Tests use SQLite with foreign keys enabled unless `TEST_DATABASE_URL` is set. For PostgreSQL verification, point `TEST_DATABASE_URL` at an **empty, disposable test database** using the `postgresql+psycopg://` scheme; tests create and drop their tables. Never point tests at a development database containing records you want to keep.

For an explicit SQLite-only local preview, set `DATABASE_URL=sqlite:///clubhub.db` in `.env`; this is a preview convenience, not the agreed deployment database.

Before merging, verify migrations and run the full app suite against a separate disposable PostgreSQL database. On December 1, 2026, the expense branch passed 56 tests on PostgreSQL 17.12 and 55 on SQLite (one PostgreSQL-only concurrency check skipped). The PostgreSQL migration reached `c8e21f3a9012` and Alembic detected no schema drift. Hosted app verification remains pending. See [foundation handoff](docs/FOUNDATION.md) and [Codex feature prompts](docs/CODEX_PROMPTS.md). Never commit credentials or populated environment files.


## Trying events and attendance

1. Sign in as an officer. Open **Events → Create event**, pick the date, type a time like `7:30 PM`, and save. ClubHub uses EST (UTC−5) year-round.
2. Open the event to edit its details or review the delete-confirmation screen. Visiting that screen does not delete anything.
3. Sign out and use a member account. Open the event, choose Attending, Unavailable, or Unsure, and save. Reload or sign in again to verify persistence. Change or remove your response as needed.
4. Sign in as an officer and open View attendance on that event. Counts and participants reflect stored responses.
5. Members cannot create/edit/delete events or open the officer attendance page, even by entering its URL directly.

Deletion removes event RSVPs and preserves linked expenses without their event association.

See [event and attendance handoff](docs/EVENTS_ATTENDANCE.md).

## Trying expenses

1. Sign in as an officer and open **Expenses**. Choose **Record expense**, enter the amount, category, date, and description, and optionally link an event.
2. Save the expense, then filter the history by category, event, or **No linked event**. The total and both breakdowns include every matching entry across all pages.
3. Edit the expense or delete it from the confirmation page. Members cannot access the expense pages.


## Hosted demo setup

[Deployment guide](docs/DEPLOYMENT.md) covers the existing Render service and Supabase project, private configuration, and the remaining hosted checks.
