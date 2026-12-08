# Recurring schedules and manual dues — December 8, 2026

## Scheduling contract

`EventSeries` owns a frequency and club. Concrete `Event` rows have optional series IDs and stable sequence positions. Existing events keep null series fields. A composite foreign key prevents a series from crossing clubs.

Creation accepts daily, weekly, every two weeks, or monthly through an inclusive end date. It creates at least two and at most 104 dates within 730 days, atomically. Monthly generation anchors to the starting day (January 31 → February 28 → March 31). Date entry/display remains fixed EST; UTC instants are stored.

Editing one occurrence retains its series membership. Editing it and following positions reschedules those positions from the new anchor, including previously customized dates; deleted positions stay deleted. Frequency and number of dates are fixed after creation. Create a new series to change those. Event IDs and their RSVPs stay intact. Deleting one/following dates cascades their RSVPs and clears expense associations, preserving expense records.

`GET /events/schedule?month=YYYY-MM&scope=club|all` reads only active memberships. Desktop renders a month table, smaller widths an agenda. `POST /events/<id>/open` explicitly selects an authorized event's club before opening its details. The existing event list/search/filter views remain available.

## Dues contract

- `DuesCharge`: immutable amount/currency, title/details, due date, creator, and cancellation history. USD is the default; CAD, EUR, GBP, and AUD are also supported.
- `DuesAssessment`: one assignment per charge/member, with composite foreign keys enforcing both charge and membership club identity. All-active assignment includes officers and is a snapshot. Deactivation preserves the ledger but removes that member's access to the club.
- `DuesPayment`: exact decimal amount, payment date/method/note, recorder, and correction history. Unique submission keys protect normal charge/payment form replays. Club row locks serialize payment writes and officer/membership changes.
- Outstanding balance is the charge minus nonvoided payments (zero for canceled charges). Full payments, partial payments, unpaid balances, overdue dates, and canceled charges are distinguishable. Overdue means a positive balance after the due date in EST.
- Corrections void an entry with actor/time/reason; they do not delete its original amount. Canceling a charge requires no active payments and affects every assigned member. Refunds and payment collection happen outside the app.
- Charges cannot be edited in place: cancel/reissue for a correction. New joiners can receive an individual charge. No automatic billing, reminders, financial exports, or accounting integration is included.

Members can read only their own assessments and payments. Officers can manage/read the selected club, including inactive members' retained history. All writes require officer authorization, CSRF, and matching form club context. Payment amounts are positive, bounded to Numeric(12,2), reject fractional cents/nonfinite values, and cannot exceed the balance. Received payments cannot be dated in the future. Totals are computed across all records before pagination/filtering and remain separate by currency. Dues responses use private/no-store caching.

## Migrations and integration

The branch depends on the earlier membership, UI, and dark-mode changes. Apply `flask --app clubhub db upgrade` after backing up the deployment database. Revisions `e1a40b8c9200` and `f2b51c9d0300` add series metadata and the dues ledger. New tables receive the existing PostgreSQL server-only RLS/revocation protections; Flask connects as table owner. No browser database credentials are introduced.

Existing accounts/events/RSVPs/expenses/invitations are preserved. Rollback requires restoring a backup; downgrade intentionally refuses to discard schedule/financial history. SQLite is a local preview/test convenience; PostgreSQL is the deployment target.

## Verification

PostgreSQL 16.15: the full suite passed 121 tests before ten additional dues validation/membership cases were added; the final focused run passed all 42 dues/recurrence cases, including those additions. Final SQLite full suite: 125 passed, 6 PostgreSQL-specific skips. Five theme behavior tests passed. PostgreSQL includes simultaneous overpayment and duplicate-payment submissions. Legacy migration tests preserve preexisting records and run Alembic schema checks on both databases. The preview upgrade reached `f2b51c9d0300` and `db check` found no drift.

Browser checks covered weekly creation, separate schedule dates, desktop calendar/mobile agenda, all-club event opening/context switching, roster charges, partial payments, server overpayment feedback/focus, voiding and rerecording payment history, 390px dues rows without horizontal overflow, member-private balances after a fresh sign-in, and light/dark dues styling. Preview examples use UConn Running with four January practices and a spring dues charge. Hosted rollout, actual screen-reader behavior, other browser engines, and real mobile devices remain unverified.
