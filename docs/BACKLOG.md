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
