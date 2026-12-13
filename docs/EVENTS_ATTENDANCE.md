# Event and attendance handoff — 2026-11-17

## Completed locally

- Officers can create, edit, and confirm deletion of events.
- Members can browse upcoming/past events, open details, and create/change/remove their own RSVP.
- Officers see attendance counts and the participant list.
- Dashboard event cards link to RSVP controls and show the current user's response; officer dashboard includes recorded expense totals.
- Forms validate server-side, protected routes check roles, and state-changing requests require CSRF tokens. Client-supplied RSVP user IDs are ignored.
- Event times are entered and shown in US Eastern Time (`America/New_York`: EST in winter, EDT in summer), with UTC instants stored in the database. See the Eastern Time decision of 2026-12-13. Officers choose a date and type a time with AM or PM. Event lists are paginated and include empty states and responsive layouts.

## Validation

32 pytest cases passed on SQLite with foreign keys enabled. Coverage includes auth, CSRF, officer-only event changes, invalid inputs/dates, UTC formatting, escaped descriptions, RSVP changes/removal, forged identity, single-response uniqueness, saved responses across browser sessions, upcoming/past pagination, missing/deleted events, participant counts, and preservation of expenses after deleting an event.

Browser verification completed: officer created a practice, member viewed it and saved Attending, then the officer opened attendance and saw one attending participant. The demo practice remains in the local preview database for manual testing. The source archive excludes that database and all environment secrets.

Live PostgreSQL integration, row-lock/concurrency behavior, and production deployment have not been verified. No schema migration is needed because this feature reuses the foundation models. 32 cases include the original 11 foundation cases.

## Source and integration status

The implementation is in the local source package only. GitHub has not been updated, no PR is open, and no changes have been merged. Clone the current repository in an authenticated environment, create a feature branch, compare this package against current teammate work, and integrate the changes with review. Review DECISIONS.md before parallel feature work.

## Next phase

Implement officer expense CRUD, filters, and category/event totals. Agree on currency, categories, and form validation before that work. Then verify the whole workflow with PostgreSQL and deployment persistence.
