# Foundation verification - 2026-11-10

Branch: `feature/flask-foundation`. Initial assessment: repository contained only planning files; no existing application, tests, migrations, or deployment. The supplied proposal PDF text was inspected and agrees with `docs/proposal.txt`; document content was treated as project reference, not independent instructions.

## Automated checks actually run

- `python -m pytest -q`: 18 passing tests using a migrated, isolated SQLite database for each test. Covers valid/invalid login, password hashing, logout, anonymous access, no registration/GET logout, missing CSRF rejection, forged-role member write denial, event validation, DST boundaries, UTC conversion, escaped output, missing events, member reads, persisted records in a new app instance, RSVP uniqueness, database-level RSVP cascade/expense unlinking, Decimal totals, positive-amount constraint, seed repeatability and all-or-nothing input validation, and migration down/up.
- `flask --app clubhub db upgrade`: initial migration applied to a fresh local SQLite database.
- `flask --app clubhub seed-demo`: two local demo accounts created from ignored `.env` configuration.
- `flask --app clubhub db check`: no schema drift detected.
- `flask --app clubhub db upgrade --sql` with a placeholder PostgreSQL URL: successfully generated transactional PostgreSQL SQL, including unique RSVP and foreign-key delete actions. No PostgreSQL connection was made.
- `git diff --check`: passed.

## Limits

Browser access host was unavailable. Native Computer Use then stopped because it could not confidently determine Chrome's current URL. No browser inputs were performed. Desktop/mobile visual layout and browser workflows have **not** been verified. Flask test-client requests validate server behavior and rendered HTML, not browser operation.

No local PostgreSQL server/container runtime was found. PostgreSQL migration SQL can be generated offline; execution, persistence, concurrency, and constraints on PostgreSQL remain unverified. No remote hosting resources were created. Week 1 remains open until the browser, PostgreSQL, and hosted persistence checks pass. Do not start Week 2 feature work merely because the scaffold runs.

## Required manual checks

1. Configure a fresh PostgreSQL database, run `db upgrade`, seed accounts, and start the app using README commands.
2. Open the app in a desktop browser. Log in as officer, confirm empty state, and submit an empty create-event form. Confirm field errors. Create a future practice with title, location, and description; verify details and dashboard entry.
3. Log out and log in as member. Read that event, confirm there is no create control, and directly visit `/events/new`; expect 403.
4. Stop and restart the server without dropping/recreating the database. Open a new browser session, log in, and verify the event remains.
5. Repeat at 390px width; check navigation, form labels/errors, date-time entry, keyboard focus, long titles/locations, and absence of horizontal overflow.
6. Deploy the reviewed branch after team integration, apply migrations, repeat the officer-write/member-read flow, restart/redeploy, and confirm persistence on the managed PostgreSQL database.

Next milestones: event editing/deletion with confirmation, own-RSVP create/update/removal and officer attendance views (Week 2); expense CRUD/validation/filtering/totals and dashboard integration (Week 3); full browser/deployment demonstration (Week 4). The current model constraints are preparation, not evidence that unimplemented feature workflows work.
