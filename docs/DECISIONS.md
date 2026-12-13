# Shared interface decisions

Status: dated decisions below record implemented contracts. The latest multi-club decision supersedes the original single-team and invite-only-account assumptions.

Before parallel feature work, agree on:

- Python version and dependency management; migration tool and project layout.
- User identity fields, login identifier, role representation, and demo-account seeding.
- Event datetime/timezone handling, required fields, route names, and form contracts.
- RSVP routes, response values, removal behavior, and attendance visibility.
- Expense categories, currency/precision, amount validation, filter semantics, and event association.
- Deployment host and environment configuration.

Already specified in the proposal: PostgreSQL persistence; unique RSVP per user/event; deleting an event cascades RSVPs and clears expense associations; no public registration; server role checks; hashed passwords; CSRF protection.

Record decisions below with date, decision, rationale, and affected areas.


## Foundation implementation choices — 2026-11-10

Provisional choices for teammate review before integration:

- Python 3.12+, Flask application factory (`clubhub.create_app`), Flask-Migrate/Alembic, SQLAlchemy model definitions in `clubhub/models.py`.
- User has name, normalized lowercase unique username, password hash, and member/officer role. Accounts are created by a local CLI command with a private password prompt.
- Event has title, timezone-aware `starts_at`, location, description. Store instants in UTC and show them in EST (UTC−5 year-round).
- RSVP has user_id, event_id, and response; a named unique constraint prevents duplicate user/event pairs. Foreign keys cascade RSVP deletion.
- Expense has Numeric(12,2) amount, free-text category, calendar date, description, and nullable event_id with ON DELETE SET NULL. Currency and allowed categories remain open; officer summary shows no currency symbol.
- Routes currently implemented: GET/POST /login, POST /logout, GET / (signed-in dashboard), GET /officer (officer-only stored expense total). Event, RSVP, and expense form/route contracts remain to be agreed.
- Sessions are signed, HttpOnly, SameSite=Lax, and expire after eight hours. Secure cookies default on; explicit local HTTP configuration turns them off. All POST forms use CSRF protection.
- SQLite may be used explicitly for local preview/fast tests; PostgreSQL remains the application database target.


## Invite-only account creation — 2026-12-01

- Signed-out visitors at `/` start at `/register`, with a link to `/login` for existing users. Protected deep links continue to send signed-out visitors to sign-in.
- Officers manage the club’s one active five-digit invitation code at `/officer/invitations`. The code can create multiple member accounts and expires after seven days. Generating a replacement invalidates the previous code.
- The code is derived from a random seed with the Flask secret, so officers can revisit the page without storing the digits directly. The database table remains server-only. Registration rate limits failed code checks. Existing long invitations have no active club slot. Officers generate a five-digit code after the change deploys.


## Event/attendance implementation choices — 2026-11-17

These local implementation contracts are ready for teammate review:

- GET /events lists paginated upcoming events (20/page); ?period=past lists previous events. GET /events/<id> shows event details and only the current user's response.
- GET/POST /events/new and /events/<id>/edit require officer role. Required title/location/description fields are trimmed and length-limited. Officers choose an EST date and type a time with AM or PM. The app converts it to UTC for storage and displays the date and time in EST.
- GET /events/<id>/delete displays confirmation; POST with a valid CSRF token deletes. Linked expenses survive with event_id cleared, and event RSVPs cascade away.
- POST /events/<id>/rsvp validates attending/unavailable/unsure and writes the signed-in user's response. Client-supplied identity is ignored. A PostgreSQL/SQLite ON CONFLICT upsert enforces one response per user/event.
- POST /events/<id>/rsvp/remove removes only the signed-in user's response; repeating it is safe. GET requests do not change RSVP records.
- GET /events/<id>/attendance is officer-only and shows counts plus names/usernames of people who responded. Nonresponders are not counted as unavailable.
- PostgreSQL writes lock the event row before RSVP changes, editing, or event deletion. A disposable PostgreSQL test verified that simultaneous first submissions and simultaneous updates from two authenticated sessions for one member and event both succeed and leave one RSVP row.
- Upcoming dashboard cards link to event details/RSVP controls; officers additionally see total recorded expenses.
- No model changes were required, so this update adds no schema migration. WTForms >=3.3 is now an explicit dependency for its SelectChoice API.


## Hosted demo choices — 2026-11-17

Use Supabase PostgreSQL in the UConn organization and the Free Render Python web service in Malcolm's workspace. Flask handles login, and Supabase client roles have no table grants or policies. Gunicorn runs one worker with four threads, startup applies Alembic migrations, and `/healthz` checks database connectivity. Hosted configuration requires PostgreSQL, a stable secret of at least 32 characters, and secure session cookies. Row-level security protects server-only tables. The deployment configuration is on `main`. See DEPLOYMENT.md for hosted status and connection-secret requirements.

## Expense implementation choices — 2026-12-01

- `/expenses` provides officer-only history, category and event filters, and decimal totals across all matching records. Officers can filter for expenses with no linked event. The dashboard links to the history and shows the total across all expenses.
- Officers can add, edit, or delete expenses through CSRF-protected forms. Amounts must be positive, fit the existing `Numeric(12,2)` column, and contain no fractional cents. Date, category, and description are required. Event links are optional and cleared when an event is deleted.
- Categories use trimmed free text and filters match the saved category exactly. Amounts use two decimal places without a currency symbol while the team settles the currency and category rules. The existing schema supports these choices without a migration.


## Multi-club membership and account management — 2026-12-07

User-requested expansion: one account may belong to multiple clubs; club creation is immediate and the creator becomes its first officer. See [MULTI_CLUB.md](MULTI_CLUB.md) for the shared model, route, permission, migration and verification contract. Clubs retain independent invitations, rosters, events and expenses. Membership deactivation affects only that club. Account password changes and recovery are controlled by the account holder and revoke other sessions.

Club context is selected by POST and revalidated from the database on every request. Club writes lock their club row before authorization to serialize officer changes and prevent removing the last active officer concurrently. Hidden form context detects stale forms after a switch in another tab. Names and descriptions are escaped by Jinja. Public account registration does not confer access to any existing club.


## Interface cleanup — 2026-12-07

Keep Flask/Jinja and the green identity. Adopt a shared sidebar/mobile navigation shell, direct club switching, semantic CSS tokens, native grouped forms, account security disclosures, and explicit error recovery. Dashboard summaries and event search/RSVP filters are read-only and club-scoped; no migration is required. All membership and officer permission rules remain enforced on the server. See [UI_REFRESH.md](UI_REFRESH.md) for the complete scope, review findings, measurements and verification limits. Lucide symbols are served locally with their upstream license notices, without a runtime icon/CDN dependency.

## Appearance preferences — 2026-12-07

Offer Light, Dark, and System in the workspace navigation and on signed-out pages. System is the default and follows device changes. Save the preference in browser storage, synchronize tabs, and reapply it when restoring cached pages. Apply the resolved theme before the stylesheet to avoid a light flash. Preferences are browser-specific and do not require an account or database migration. If storage is blocked, switching still works for the current page; without JavaScript, the site keeps its light appearance and hides the inactive control.

Dark mode uses charcoal-green surfaces, off-white text, and separate semantic tokens for accent text and filled controls. Native form controls use the matching CSS color scheme. Validation: five Node behavior tests and four targeted Flask checks passed; desktop event/sign-in forms and the 390px dashboard/menu were visually checked. Measured dark text contrast ranges from 6.28:1 for primary button text to 13.96:1 for body text; input borders measure 4.06:1 against the surface. OS changes, blocked storage, cross-tab events, and cache restores were tested in the JavaScript harness; real device OS switching and assistive technology were not tested. Run behavior checks with `node --test tests/theme.test.cjs`.

## Recurring schedules and dues — 2026-12-07

User-requested extension, implemented in that order. Recurrences create a finite series of concrete events (daily, weekly, every two weeks, or monthly, through a required end date; at most 104 dates within two years). Monthly dates use the last available day when needed. Each occurrence retains independent RSVP and expense associations. Officers can edit/delete one date or that date and following series positions; edits retain event IDs and RSVPs, and series changes reschedule the selected positions from the edited date. The month schedule can show the selected club or all active memberships; opening another club's event explicitly switches context by POST. Existing fixed EST behavior is retained.

Dues are manual records: officers issue a fixed charge with a currency and due date to all currently active members or one member. Later joiners are not automatically charged. Members can see only their own assessments/payments; officers see their selected club. Record partial/full payments using exact decimals, prevent overpayment and duplicate submission, and retain a correction trail by voiding entries rather than deleting payments. An unpaid charge can be canceled with a reason. Totals remain separate by currency. Club locking, CSRF, membership checks, and stale-club detection apply to all writes. New tables require PostgreSQL migrations and the existing server-only RLS protections.

## Calendar export — 2026-12-13

Members can add club events to their own calendar apps. Each event page offers an `.ics` download (`GET /events/<id>/calendar.ics`) and an "Add to Google Calendar" link. The event list offers `GET /events/calendar.ics`, which contains every upcoming event in the current club (at most 500). Both routes use the existing session login and the current-club check, so members and officers see only their selected club's events, and inactive members get nothing. No migration is needed.

Times are written in UTC, so calendar apps show the instant the app stores in each viewer's own time zone. Events have no end time, so exported entries last one hour. UIDs are `event-<id>@<host>`, so re-importing updates an entry instead of duplicating it in apps that support updates. The Google link sends the event's title, time, location and description to Google only when a member clicks it. The export is a one-time download, not a live subscription feed: a subscription would need per-member secret URLs, because calendar apps cannot send the session cookie. That is possible follow-up work.

Validation: `tests/test_calendar_export.py` covers login and club scoping, inactive membership, the past-event exclusion, RFC 5545 escaping, line folding (with multibyte characters) and the Google link. The output also parsed with the `icalendar` Python library. The event page and list were checked visually at 1280px and 390px. Importing into real Apple, Google and Outlook calendars was not tested.

## Eastern Time with daylight saving — 2026-12-13

Supersedes the earlier "EST (UTC−5 year-round)" rule. Event times are entered and shown in `America/New_York`, so they are EST (UTC−5) in winter and EDT (UTC−4) during daylight saving time. Pages show the matching EST/EDT label. Instants are still stored in UTC. Reason: the calendar export converts times correctly, so under fixed EST a 7:00 PM July event appeared at 8:00 PM in members' calendars, and real clocks in the club's area follow daylight saving.

- Recurring series keep the same local wall-clock time across daylight saving changes (a weekly 7:00 PM practice stays at 7:00 PM).
- A time skipped when clocks spring forward (2:00–2:59 AM on that date) is rejected with a message. A repeated fall-back time (1:00–1:59 AM) uses the first occurrence (EDT).
- Migration `a7c3d2e41b00` keeps the wall-clock time officers originally typed and recalculates the stored instant for existing events. Only events during daylight saving time move (one hour earlier in UTC). Winter events and all other timestamps are unchanged. It has a downgrade that restores the old values.
- `tzdata` is added to requirements so the time zone rules don't depend on the host's system files.

Validation: `tests/test_eastern_time.py` covers summer and winter entry and display, calendar export, a weekly series across the spring change, skipped and repeated times, and migration upgrade and downgrade on SQLite. Existing time tests were updated to expect EDT for July. The full suite passed on SQLite and on a local PostgreSQL 16 database. The migration was also run up and down by hand on PostgreSQL 16, with no schema drift. It has not been run against the hosted database. Back up the hosted database before deploying, because startup runs migrations automatically.
