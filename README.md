# ClubHub

A club sports team management application for CSE 4095 — Agentic Programming.

ClubHub helps student athletes and team officers coordinate events, attendance, and team expenses in one place. One account can belong to multiple clubs, with independent member/officer roles for each club.

## Project status

Events, attendance, and expense management are on `main` (expense PR #2 merged December 1, 2026). The multi-club membership change adds self-service club creation, club-specific rosters/invitations, and personal account settings. Hosted deployment of this change requires the migration and review steps in [the deployment guide](docs/DEPLOYMENT.md).

## MVP

- **Events:** officers create, edit, and delete practices, tournaments, and meetings; members browse upcoming events and details.
- **Attendance:** signed-in members set or change attending, unavailable, or unsure; officers view totals and participants.
- **Expenses:** officers create, edit, delete, and filter expenses; review totals by category or event.
- **Clubs:** create a club immediately, become its first officer, invite members, and switch between clubs from **My clubs**.
- **Rosters:** members view their club's active roster; officers search/filter it, promote/demote officers, and deactivate/reactivate memberships. At least one active officer must remain.
- **Accounts:** self-service account creation, profile name/password changes, one-time recovery codes, session revocation, password hashing, and CSRF protection. Joining a club requires its officer-shared invitation.
- **Access:** roles are per club. Events, attendance, expenses, invitations, and summaries are scoped to the selected club.
- **Recurring schedule:** create daily, weekly, fortnightly, or monthly series; edit one date or that date and following dates. Browse a month calendar or mobile agenda for one club or all your clubs.
- **Dues:** officers issue roster or individual charges, record partial/full payments, and retain payment corrections. Members view their own balances and history. Totals are grouped by currency.

Payment processing, university integrations, and automatic travel booking are outside scope. Announcements, CSV export, equipment inventory are stretch goals after the MVP passes verification.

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

Each account command privately prompts for a password (12+ characters) and confirms it. Existing accounts retain their original passwords. Open the local URL printed by Flask. The first screen offers account creation and sign-in. New accounts receive a recovery code to save privately, then continue to **My clubs** to create a club or use an officer-shared join link. Demo account commands attach prepared users to the first club (or create an Original club on an empty database).

To invite someone, select the intended club, open **Roster → Invite members**, generate a code, and privately share both the club-specific join link and five-digit code. Recipients sign in or create an account, then enter the code on the join page. One code per club is active at a time and expires after seven days. Replacing a code affects only that club. Existing users can join additional clubs with the same account; their roles may differ between clubs.

To start a club, choose **My clubs → Create a club**, enter its name and description, then follow the setup links to invitations, roster, and first event. No approval queue is required. Inactive memberships cannot rejoin through a code; an officer must reactivate them.

**Account settings** changes your display name and password across all clubs. A password change signs out other sessions and rotates your recovery code. **Forgot your password?** accepts your saved single-use recovery code. Existing users should generate a recovery code in Account settings before losing password access. Club officers cannot reset another person's global password.

```sh
python -m pytest -q
```

Tests use SQLite with foreign keys enabled unless `TEST_DATABASE_URL` is set. For PostgreSQL verification, point `TEST_DATABASE_URL` at an **empty, disposable test database** using the `postgresql+psycopg://` scheme; tests create and drop their tables. Never point tests at a development database containing records you want to keep.

For an explicit SQLite-only local preview, set `DATABASE_URL=sqlite:///clubhub.db` in `.env`; this is a preview convenience, not the agreed deployment database.

Before merging, verify migrations and run the full app suite against a separate disposable PostgreSQL database. On December 1, 2026, the expense branch passed 56 tests on PostgreSQL 17.12 and 55 on SQLite (one PostgreSQL-only concurrency check skipped). The PostgreSQL migration reached `c8e21f3a9012` and Alembic detected no schema drift. Hosted app verification remains pending. See [foundation handoff](docs/FOUNDATION.md) and [Codex feature prompts](docs/CODEX_PROMPTS.md). Never commit credentials or populated environment files.


## Trying events and attendance

Select the intended club from **My clubs** first. The current club is shown above every signed-in page. Forms detect a club switch in another tab before applying changes.

1. Sign in as an officer. Open **Events → Create event**, pick the date, type a time like `7:30 PM`, and save. ClubHub uses US Eastern Time and adjusts for daylight saving automatically (EST in winter, EDT in summer).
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


## Trying recurring events and dues

Officers: choose **Events → Create event → Repeat**, select a frequency, and set **Repeat through**. The series is limited to 104 dates within two years. Each date has its own RSVP; editing/deleting offers **Only this date** or **This and following dates**. Monthly dates use the last available day when needed. A weekly 7:00 PM series stays at 7:00 PM local time across daylight saving changes.

Open **Events → Schedule** to choose a month and show the current club or all active club memberships. Desktop uses a calendar; narrow screens use a dated agenda. Opening another club's event switches your workspace to that club.

Open **Dues → Create charge** to set a name, amount, currency, due date, and all active members or one member. Charges include officers; later joiners are not automatically charged. Open a member's charge to record money received outside ClubHub. Partial payments reduce the balance; excess payments are rejected. To correct an entry, void it with a reason, then record a replacement. A charge with no active payment entries can be canceled for all assigned members. Historical entries are retained.

Members see only their own dues for the selected club. Officers see club-wide search, charge/status filters, and totals by currency. This is manual recordkeeping, with no online collection or refunds. See [scheduling and dues](docs/SCHEDULING_DUES.md) for migrations and verification.

## Hosted demo setup

[Deployment guide](docs/DEPLOYMENT.md) covers the existing Render service and Supabase project, private configuration, and the remaining hosted checks.
