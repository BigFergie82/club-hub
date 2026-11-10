# ClubHub

A club sports team management application for CSE 4095 — Agentic Programming.

ClubHub helps student athletes and team officers coordinate events, attendance, and team expenses in one place. The MVP serves one team.

## Project status

Repository setup and planning. Application code, database migrations, demo accounts, and deployment are not implemented yet.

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

Setup commands will be added with the first working Flask foundation. No install or run command is available yet. Never commit credentials or populated environment files.
