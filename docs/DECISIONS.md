# Shared interface decisions

Status: open questions; no application contracts have been finalized.

Before parallel feature work, agree on:

- Python version and dependency management; migration tool and project layout.
- User identity fields, login identifier, role representation, and demo-account seeding.
- Event datetime/timezone handling, required fields, route names, and form contracts.
- RSVP routes, response values, removal behavior, and attendance visibility.
- Expense categories, currency/precision, amount validation, filter semantics, and event association.
- Deployment host and environment configuration.

Already specified in the proposal: PostgreSQL persistence; unique RSVP per user/event; deleting an event cascades RSVPs and clears expense associations; no public registration; server role checks; hashed passwords; CSRF protection.

Record decisions below with date, decision, rationale, and affected areas.
