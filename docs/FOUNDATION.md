# Foundation handoff — 2026-11-10

## Delivered

Flask application factory; SQLAlchemy models for users, events, RSVPs, and expenses; initial Alembic migration; prepared-account CLI; hashed passwords; session login and POST logout; CSRF protection; member/officer decorators; simple upcoming-events dashboard; officer-only expense total; local setup and feature prompts.

## Validation completed

- 11 pytest tests passed using SQLite with foreign-key enforcement.
- Migration upgrade, downgrade, re-upgrade, and schema-drift check passed using a disposable SQLite database.
- Browser verified officer login, dashboard, officer summary, and logout. Preview data stayed in the scratch workspace and is not included in this package.
- Dependency versions tested are recorded in requirements-tested.txt. To reproduce them, install `python -m pip install -r requirements-tested.txt` inside your own virtual environment.

## Before integration

This is a local source package, not a GitHub clone. No foundation code has been committed, pushed, merged, or deployed. The GitHub connector cannot access the new private repository and terminal Git is not authenticated. The existing GitHub repository still contains the earlier planning files.

Clone the repository in an authenticated local environment. Create a feature/foundation branch from current main, compare this package with the current repository, and copy in the implementation while preserving teammate changes. Review the provisional schema/route choices in DECISIONS.md with the team, run the checks below, and open a draft PR for another member to review.

## Required follow-up

- Run pytest with TEST_DATABASE_URL pointing at an empty disposable PostgreSQL database. The fixture creates and drops its tables.
- Run migration upgrade/downgrade/upgrade and schema-drift checks on a separate empty PostgreSQL database. Do not downgrade a database containing data you need to keep.
- Implement event management, RSVP controls, expense CRUD/filters, validation forms, confirmation flows, and their tests on separate feature branches.
- Finalize currency, categories, event timezone inputs, and feature route contracts with the team.
- Complete production hosting configuration, HTTPS cookie settings, login abuse protection, and deployed persistence verification before production use. No deployment has been configured.

See CODEX_PROMPTS.md for scoped implementation prompts matching the proposal's team responsibilities.
