# Starter backlog

These are planning tasks, not completed functionality or GitHub issues. Ownership follows the proposal and can change by agreement.

## Week 1: foundation — Malcolm, with team agreement

- [ ] Team review of foundation contracts selected in DECISIONS.md.
- [x] Create Flask application structure, dependency declarations, and documented setup.
- [x] Add PostgreSQL-compatible models and migrations for users, events, RSVPs, and expenses (SQL generation verified; PostgreSQL execution pending).
- [x] Enforce RSVP uniqueness and event deletion rules at the database level (tested on SQLite; PostgreSQL runtime verification pending).
- [x] Add hashed demo accounts, session login/logout, CSRF protection, and server role checks (automated checks pass; browser checks pending).
- [ ] Deploy a basic database-backed workflow and verify saved records survive a reload/new session.

## Week 2: events and attendance — Hiu and Sean

- [ ] Add responsive navigation, dashboard, upcoming events, and event details.
- [ ] Add officer event creation, editing, deletion, validation, and delete confirmations.
- [ ] Add member RSVP creation, updates, and removal, plus officer counts/participant lists.
- [ ] Verify anonymous access, officer-only writes, own-RSVP restrictions, duplicate/concurrent responses, and deletion behavior.

## Week 3: expenses and integration — Maximus, with team integration

- [ ] Add officer expense creation, editing, deletion, and confirmation.
- [ ] Validate amount, category, date, description, and optional event association.
- [ ] Add history filters and category/event totals using exact monetary arithmetic.
- [ ] Integrate officer dashboard expense summaries.
- [ ] Test calculation accuracy, permissions, filters, and preservation of expenses after event deletion.

## Week 4: verification and demonstration — all members

- [ ] Test the full MVP in browsers and on the deployed database.
- [ ] Verify permissions, CSRF rejection, validation, persistent writes, and deployment configuration.
- [ ] Document setup, migrations, demo seeding, hosting, and known limitations.
- [ ] Demonstrate officer event creation → member RSVP → officer expense entry → reload/new session persistence.
- [ ] Begin stretch goals only after core acceptance checks pass.

## Foundation handoff - 2026-11-10

Officer event creation and member event reads are implemented as the first persistence workflow. Dashboard/navigation/event pages are present; Week 2 remains unchecked because editing, deletion, and attendance are missing. See VERIFICATION.md for actual evidence and browser/PostgreSQL/deployment limits. No claim of MVP completion.
