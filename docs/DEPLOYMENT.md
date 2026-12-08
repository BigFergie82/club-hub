# Hosted demo: Supabase PostgreSQL + Render

## Chosen architecture

Render runs the existing Flask/Jinja app using Gunicorn. Supabase provides PostgreSQL only. ClubHub keeps its server-side member/officer login and CSRF-protected forms; no Supabase browser client or Supabase Auth integration is required.

The intended Render web plan is Free. No paid hosting service has been created. Supabase project `club-hub` has been created in the confirmed UConn organization, in us-east-1. Project reference: `pckyqvtefyyrkxgadeym`.

Dashboard: https://supabase.com/dashboard/project/pckyqvtefyyrkxgadeym

The hosted database already has users, events, rsvps, expenses, and alembic_version, with Alembic revision c8e21f3a9012. These are app-owned tables; RLS is enabled, and anon/authenticated/PUBLIC client grants are revoked. The Flask server must connect as their owner. Do not add browser access policies just to silence the informational no-policy advisor: denying browser Data API access is intentional. The table-owner connection stays server-side.

## Integration status

The Flask foundation, event and attendance workflows, and `render.yaml` are on `main` through PR #1 (merge commit `4581075`). That commit went live on the existing Free Render service on December 1, 2026. The [expense pull request](https://github.com/BigFergie82/club-hub/pull/2) merged December 1, 2026. Final hosted workflow verification remains to be recorded.

The separate `feature/flask-foundation` branch has a different email-login schema. Use migrations from the username-login implementation on `main` for this deployed database.

## Required secrets

Set these in Render's private Environment settings, never in Git:

- DATABASE_URL: Supabase Connect → Session pooler, port 5432, with the real database password. ClubHub normalizes postgres:// and postgresql:// to psycopg. Passwords containing URL special characters must be percent-encoded. Prefer the session pooler for IPv4 compatibility. Do not use a publishable API key as a database password.
- SECRET_KEY: Render generates a stable random value through render.yaml. Preserve it across deploys so sessions remain valid.
- INITIAL_OFFICER_PASSWORD / INITIAL_MEMBER_PASSWORD: unique 16+ character passwords for the initial hosted demonstration accounts. Do not use the public local-preview password.

The tools used to create the Supabase project do not return its database password. Configure that secret in the provider dashboards; do not paste it into chat. If it must be reset, the account owner should complete that credential change themselves.

Hosted demo usernames are officer and member. Bootstrap creates missing accounts in one transaction and never resets an existing password. Once accounts exist, set BOOTSTRAP_DEMO_ACCOUNTS=false and remove the INITIAL_* password variables.

## Restore the existing Render service

1. Open the [existing Render service](https://dashboard.render.com/web/srv-dbudufijnfac73cut5cg) in Malcolm's workspace. It tracks the GitHub repository's `main` branch on the Free plan in Virginia.
2. Match the production configuration in `render.yaml`. Use `pip install -r requirements.txt` to build, `sh scripts/start.sh` to start, and `/healthz` for the HTTP health check. Set production environment variables and required secrets in the service's Environment page.
3. Deploy `main`. Startup runs forward Alembic migrations, optionally bootstraps both demo accounts, and starts Gunicorn bound to `0.0.0.0:$PORT`. The demo uses one web instance and one Gunicorn worker.
4. Check that [the public health endpoint](https://club-hub-csjc.onrender.com/healthz) returns HTTP 200, [the login page](https://club-hub-csjc.onrender.com/login) loads, and both demo accounts exist. Disable bootstrap, remove the two initial password variables, and confirm the next deploy stays healthy.
5. After the reviewed expenses PR reaches `main`, deploy that commit. Create an event as an officer, RSVP as a member, and record a linked expense as an officer. Verify member access restrictions and confirm the records survive a fresh login and a service restart.

render.yaml was validated against Render's published JSON Schema. Render CLI is not installed, so platform-aware CLI validation remains pending. Run `render blueprints validate render.yaml` where the authenticated CLI is available before applying it.

## Operational limits

The Render Free web service sleeps after inactivity. Supabase Free projects pause after inactivity and have quota limits; review current provider dashboards. No paid resources or upgrades have been authorized here.

Login throttling allows 10 POST attempts per normalized username per minute. For this single-worker class demo it uses memory and resets on process restart. A persistent shared rate-limit backend is required before multi-worker scaling or sustained production use. Secure cookies, TLS-required PostgreSQL connections, trusted Render hostname, and browser security headers are configured for the hosted environment.

## Verification evidence

- 40 local pytest cases passed, including hosted-config rejection of SQLite/weak secrets, health-check error handling, bootstrap repeatability, login throttling, and the existing event/attendance checks.
- Render Blueprint passed current published JSON Schema validation.
- Alembic-generated PostgreSQL schema was successfully applied to the new Supabase project.
- Hosted queries confirmed RLS on all app tables and no anon/authenticated SELECT privilege on users.
- Live PostgreSQL transaction checks passed for RSVP upserts, event/RSVP cascades, expense preservation, exact amounts, and rejection of invalid amounts; test records were rolled back.
- The Supabase security advisor reported only informational RLS-without-policies notices, which are intentional for this server-only access model.
- SQLite migration upgrade and schema-drift check passed. Gunicorn configuration/app import check passed.
- On December 1, 2026, all 56 tests passed on a disposable local PostgreSQL 17.12 database. The suite covered concurrent RSVP writes, officer permissions, decimal expense totals and filters, and event deletion. A separate clean PostgreSQL database migrated to `c8e21f3a9012`, with row-level security enabled on all five application tables and no Alembic schema drift.
- A local Edge smoke test at desktop and mobile widths verified officer event creation, member RSVP, officer linked expense entry, member access restrictions, category filtering, and persistence after a fresh login and local service restart. This smoke test used a disposable SQLite file.
- The hosted baseline returned HTTP 200 for `/healthz` and `/login`. A read-only Supabase query confirmed Alembic revision `c8e21f3a9012` and both demo accounts with their expected roles.
- After bootstrap was disabled and both initial password variables were removed, Render redeployed `4581075`. The public health and login endpoints both returned HTTP 200 again.
- The final hosted event, RSVP, and linked-expense workflow and persistence checks remain pending the reviewed expense deployment.

Official references:
- https://supabase.com/docs/guides/database/connecting-to-postgres
- https://supabase.com/docs/guides/api/securing-your-api
- https://render.com/docs/deploy-flask
- https://render.com/docs/blueprint-spec


## Multi-club rollout

1. Have a teammate review the membership PR. Back up the database and verify that a restore is available before deploying revision `d9f32a7e8100`.
2. Deploy the application and forward migration together in a maintenance window. Old application code expects `users.role` and must not run against the new schema. The migration creates **Original club**, copies every existing user's role into its membership, and assigns existing events, expenses and invitations to that club. Existing account IDs, password hashes, RSVP IDs, expense links and the active invitation code are preserved.
3. Keep the same `SECRET_KEY`. Existing sessions must sign in again because sessions now carry an account version. An officer can rename Original club under **Roster → Club settings**.
4. Verify officer and member access, the original club's events/expenses, new club setup, cross-club role isolation, invitation joins, roster changes, and password recovery. Share both the join URL and code: registration itself no longer requires an invitation.
5. Run `flask --app clubhub db check`; no schema changes should be detected. New `clubs` and `memberships` tables have RLS enabled and no browser-role grants, consistent with the existing server-only architecture.

This migration is deliberately forward-only. A downgrade cannot safely merge independent clubs or roles; rollback requires restoring the pre-migration backup alongside the old code. This PR does not run migrations against the hosted database. Account recovery requires a previously saved recovery code; no email service or platform-wide administrative reset is introduced. Shared persistent rate-limit storage is still required before scaling beyond the documented demo configuration.
