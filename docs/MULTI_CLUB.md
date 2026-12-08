# Club membership implementation contract

Requested December 7, 2026: expand the original single-team MVP to multiple clubs, club rosters, and immediate guided club creation. This changes authentication/models/migrations (Malcolm), navigation/forms (Hiu), attendance scoping (Sean), and expense scoping (Maximus) together.

- A user has one login and many club memberships. Member/officer roles and active status belong to each membership, never to the global account.
- Signed-in users create a club immediately and become its first officer. Setup collects name/description, then guides the creator to invitations and the roster. Existing users join additional clubs through an officer's club-specific link and expiring code. New users may create an account before joining or creating a club.
- An explicit club selector chooses context. Every club operation rechecks active membership in the database. Event IDs, expense IDs, invitations, summaries and attendance are scoped to that club. Switching uses POST and CSRF.
- Members may view their club's roster. Officers can promote/demote and deactivate/reactivate memberships, but cannot remove the last active officer or change anyone's global password. Deactivation retains records and can only be reversed by an officer; an invite cannot bypass it.
- Account settings allow name/password changes and generating a private, single-use recovery code. Password changes/recovery invalidate other sessions. No email service is required and recovery codes are stored only as digests.
- Migration creates an `Original club`, copies existing roles into memberships, and assigns all existing events, expenses and invitations to it. User IDs, passwords, RSVPs, expenses and the active invite code survive. Club IDs are mandatory for new events/expenses.
- The migration is forward-only: collapsing independently owned clubs into the old schema would lose security boundaries. Back up before deployment and restore a backup for rollback. New tables retain server-only PostgreSQL RLS/grant protections.
- Verification must cover two clubs with overlapping users and different roles, cross-club reads/writes, deactivation, last-officer concurrency, signup/join/setup, password/session recovery, legacy migration and existing workflows on SQLite and PostgreSQL.

## Verification — December 7, 2026

- Full suite: **87 passed on PostgreSQL 16.15**. Includes concurrent RSVP updates, joining a club, and simultaneous officer demotions retaining one active officer.
- Full suite: **83 passed, 4 skipped on SQLite**; skips require PostgreSQL (three concurrency cases and its migration case).
- Both migration tests upgraded a populated original schema to `d9f32a7e8100`, preserved account IDs/passwords, RSVP records, event/expense links and invitation codes, and passed `flask db check` with no schema drift. PostgreSQL new-table RLS and SQLite FK integrity were verified.
- Browser preview backed by disposable PostgreSQL: sign-in, club switching with different roles, immediate guided creation, invitation generation, sign-in returning to a join link, and an existing user joining a third club all succeeded. At a 390px viewport, member/officer roster views and membership editing were inspected; deactivation, inactive filtering and reactivation succeeded.
- Python compilation and `git diff --check` passed. Test output contains the existing Flask-SQLAlchemy `get_engine` deprecation warning from the migration environment.
- Teammate review and hosted migration/deployment remain pending. No hosted records were changed.
