# Contributing

Use GitHub issues to define tasks with an owner, expected behavior, and acceptance checks. The starter backlog is in docs/BACKLOG.md; it has not yet been converted into GitHub issues.

## Branch and review workflow

1. Sync main and create a branch: `feature/<topic>`, `fix/<topic>`, or `docs/<topic>`.
2. Keep changes focused. Coordinate database, route, form, and role contracts in docs/DECISIONS.md.
3. Review generated code and understand it before submitting.
4. Run relevant tests and document manual browser checks. If something cannot be tested, explain why.
5. Open a pull request and request review from another member.
6. Address feedback, merge after review, and sync main.

Never commit passwords, database URLs containing credentials, session secrets, local databases, or production data. Share actual secrets through an agreed private channel. Repository administrators must invite collaborators separately using their GitHub usernames.

The review policy is a team convention until repository rules enforce it. No license has been selected; do not add one without team agreement.
