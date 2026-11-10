# Shared Codex instructions

Read README.md, docs/proposal.txt, and relevant backlog and decision records before changing code.

## Product boundaries

Build the single-team MVP: events, attendance, expenses, and member/officer access. Defer stretch goals until core workflows pass. Follow the proposed Flask/Jinja/PostgreSQL stack unless the team records an approved change.

## Implementation rules

- Check authentication and authorization on the server for every protected operation.
- Members can modify only their own RSVP; event and expense writes are officer-only.
- Hash passwords; use session authentication and CSRF protection for state-changing forms. Do not make GET requests mutate records.
- Enforce one RSVP per user/event with a database constraint and use transactions.
- Deleting an event removes its RSVPs and preserves expenses with the event association cleared.
- Validate required fields and monetary amounts. Use exact decimal money values rather than floating point.
- Use PostgreSQL-compatible migrations and keep secrets outside version control. No public registration in the MVP.

## Collaboration and verification

Use small feature branches and pull requests. Do not merge your own work without another member's review. Record shared interface decisions in docs/DECISIONS.md; describe proposed changes to other members' areas before making them.

Add meaningful pytest checks for permissions, RSVP uniqueness and updates, expense calculations, and deletion rules as those features are implemented. Verify critical browser workflows and persistence. Report checks actually run, remaining limitations, and follow-up work. Do not claim a feature works from a scaffold alone.
