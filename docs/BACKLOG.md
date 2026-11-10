# Starter backlog

These are planning tasks, not completed functionality or GitHub issues. Ownership follows the proposal and can change by agreement.

## Week 1: foundation — Malcolm, with team agreement

- [ ] Agree on shared contracts in DECISIONS.md.
- [ ] Create Flask application structure, dependency declarations, and documented setup.
- [ ] Add PostgreSQL models and migrations for users, events, RSVPs, and expenses.
- [ ] Enforce RSVP uniqueness and event deletion rules at the database level.
- [ ] Add hashed demo accounts, session login/logout, CSRF protection, and server role checks.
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
