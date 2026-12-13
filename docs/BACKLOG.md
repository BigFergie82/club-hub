# Starter backlog

Status reflects local implementation only, not GitHub integration, deployment, or teammate review. Unchecked items still need work. These entries are not GitHub issues. Ownership follows the proposal and can change by agreement.

## Week 1: foundation — Malcolm, with team agreement

- [ ] Agree on shared contracts in DECISIONS.md.
- [x] Create Flask application structure, dependency declarations, and documented setup.
- [x] Add PostgreSQL models and migrations for users, events, RSVPs, and expenses.
- [x] Enforce RSVP uniqueness and event deletion rules at the database level.
- [x] Add hashed demo accounts, session login/logout, CSRF protection, and server role checks.
- [ ] Deploy a basic database-backed workflow and verify saved records survive a reload/new session.

## Week 2: events and attendance — Hiu and Sean

- [x] Add responsive navigation, dashboard, upcoming events, and event details.
- [x] Add officer event creation, editing, deletion, validation, and delete confirmations.
- [x] Add member RSVP creation, updates, and removal, plus officer counts/participant lists.
- [x] Verify permissions, RSVP uniqueness and updates, and event deletion on SQLite and PostgreSQL. PostgreSQL tests include simultaneous submissions through two authenticated sessions for the same member and event.

## Week 3: expenses and integration — Maximus, with team integration

- [x] Add officer expense creation, editing, deletion, and confirmation.
- [x] Validate amount, category, date, description, and optional event association.
- [x] Add history filters and category/event totals using exact monetary arithmetic.
- [x] Integrate officer dashboard expense summaries.
- [x] Add local tests for calculation accuracy, permissions, filters, and preservation of expenses after event deletion.
- [x] Verify the expense workflow, filter totals, and preservation of linked expenses after event deletion against PostgreSQL.
- [ ] Confirm currency and category rules with the team. The MVP currently uses currency-neutral amounts and free-text categories.

## Week 4: verification and demonstration — all members

- [ ] Test the full MVP in browsers and on the deployed database.
- [ ] Verify permissions, CSRF rejection, validation, persistent writes, and deployment configuration.
- [ ] Document setup, migrations, demo seeding, hosting, and known limitations.
- [ ] Demonstrate officer event creation → member RSVP → officer expense entry → reload/new session persistence.
- [ ] Begin stretch goals only after core acceptance checks pass.

## Requested expansion: club memberships — December 7, 2026

The user's multi-club request supersedes the original single-team boundary. See MULTI_CLUB.md and the latest DECISIONS.md entry.

- [x] Separate global accounts from club-specific roles and active status.
- [x] Preserve existing data in Original club through a PostgreSQL-compatible migration.
- [x] Add immediate guided club creation, first-officer membership, and club settings.
- [x] Add club-specific invitations, join links, and switching between memberships.
- [x] Add searchable/paginated rosters and officer role/deactivation/reactivation controls.
- [x] Enforce cross-club isolation for events, attendance, invitations, expenses and totals.
- [x] Prevent removal of the last active officer, including concurrent PostgreSQL submissions.
- [x] Add personal name/password changes, single-use recovery codes and session revocation.
- [x] Verify setup/join/switch and roster management in a local PostgreSQL-backed browser preview, including the 390px mobile roster.
- [ ] Obtain teammate review, back up the hosted database, deploy, and record hosted acceptance checks.

## Requested expansion: recurring schedules and dues — December 8, 2026

- [x] Generate bounded daily/weekly/fortnightly/monthly series with separate RSVPs.
- [x] Edit or delete one occurrence or it and subsequent series positions, preserving expenses and existing RSVP rules.
- [x] Add a monthly schedule and mobile agenda with current-club/all-active-clubs views.
- [x] Create dues charges for a snapshot of the active roster or an individual member.
- [x] Record partial/full payments, reject overpayments and duplicate submissions, and retain correction reasons.
- [x] Add member-private balances/history, officer search/status filters, and currency-separated totals.
- [x] Verify migrations preserve existing records and match models on SQLite/PostgreSQL.
- [ ] Obtain teammate review, back up the hosted database, deploy, and verify hosted workflows.

## Requested expansion: calendar export — December 13, 2026

- [x] Download one event or all upcoming club events as `.ics`; add "Add to Google Calendar" on event pages.
- [x] Scope exports to the current club and active membership, with tests.
- [ ] Import the files into Apple Calendar, Google Calendar and Outlook to confirm they work there.
- [ ] Optional: a live subscription feed using per-member secret URLs.

## Requested change: Eastern Time with daylight saving — December 13, 2026

- [x] Use `America/New_York` (EST/EDT) for entry, display, schedules, recurrence and calendar export.
- [x] Migrate existing daylight-saving events to keep the time officers typed, with tests.
- [x] Run the migration up and down against local PostgreSQL 16.
- [ ] Back up the hosted database before deploying (startup runs migrations automatically).
