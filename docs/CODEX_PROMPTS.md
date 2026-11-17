# Starting a feature with Codex

Open the repository folder in Codex. Use a separate branch and focused chat for each feature. Start from a main branch that contains the reviewed foundation; until then, the source package supplied with the foundation handoff contains that code.

## Event management (Hiu) — implemented locally; review/integrate first

```text
Work on ClubHub's event management feature. First read AGENTS.md, README.md,
docs/proposal.txt, docs/DECISIONS.md, docs/BACKLOG.md, and the existing code.
Inspect the current branch and preserve teammates' changes.

Use the existing Flask/Jinja/PostgreSQL foundation. Create a feature branch
from the latest agreed base. Implement officer-only event creation, editing,
and deletion with title, date/time, location, description, server validation,
CSRF protection, and a deletion confirmation. Signed-in members can browse
upcoming events and see details. Reuse the existing Event model and auth
decorators. Record route/form and timezone decisions for Sean's RSVP work.
Deleting an event must delete RSVPs and preserve linked expenses with a null
event_id. Do not implement expense or RSVP editing in this feature.

Add meaningful pytest checks for role restrictions, invalid inputs, CRUD,
and deletion rules. Run the tests and exercise the critical browser workflow.
Verify against PostgreSQL when available; clearly distinguish any SQLite-only
checks. Document setup changes and any untested behavior. Open a draft pull
request for another member to review; do not merge or deploy it.
Proceed with implementation, not just a plan. Ask only for information that
blocks progress; record reasonable reversible assumptions.
```

## Attendance (Sean) — implemented locally; review/integrate first

Use the same context/review instructions, replacing the feature scope with:

```text
Implement signed-in members' own attendance creation, update, and removal
for existing events, with attending/unavailable/unsure responses. Reuse RSVP,
the database uniqueness constraint, authentication, and CSRF protection.
Accept no client-selected user identity for writes. Provide officer-only
participant lists and counts. Coordinate event-detail template changes with
Hiu. Test changing/removing responses, uniqueness/concurrent writes, other-user
access, roles, invalid responses, and missing/deleted events. Do not build
event CRUD or expenses. Prepare a draft PR; do not merge or deploy.
```

## Next feature: expenses (Maximus)

Use the same context/review instructions, replacing the feature scope with:

```text
Implement officer-only expense creation, editing, deletion with confirmation,
history filters, and totals by category/event. Reuse Expense, auth, CSRF, and
exact decimal arithmetic. Validate required fields, positive amounts with at
most two decimal places, dates, and optional event references. Confirm currency
and categories in the shared decision record. Members must not read or write
expense data. Preserve costs when an event is deleted. Test permissions,
validation, filters, decimal totals, and deletion behavior. Prepare a draft PR;
do not merge or deploy.
```

## Foundation integration (Malcolm)

```text
Review the supplied ClubHub foundation against the current repository and
proposal. Preserve teammate changes and integrate it on a feature branch.
Run the full suite against a disposable PostgreSQL database and verify fresh
migration upgrade/downgrade/upgrade. Verify login/logout and both roles in the
browser, document remaining gaps, and open a draft PR for a teammate's review.
Do not merge or deploy. Coordinate shared schema decisions before teammates
branch for event, attendance, and expense work.
```
