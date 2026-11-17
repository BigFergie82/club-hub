# Hosted demo: Supabase PostgreSQL + Render

## Chosen architecture

Render runs the existing Flask/Jinja app using Gunicorn. Supabase provides PostgreSQL only. ClubHub keeps its server-side member/officer login and CSRF-protected forms; no Supabase browser client or Supabase Auth integration is required.

The intended Render web plan is Free. No paid hosting service has been created. Supabase project `club-hub` has been created in the confirmed UConn organization, in us-east-1. Project reference: `pckyqvtefyyrkxgadeym`.

Dashboard: https://supabase.com/dashboard/project/pckyqvtefyyrkxgadeym

The hosted database already has users, events, rsvps, expenses, and alembic_version, with Alembic revision c8e21f3a9012. These are app-owned tables; RLS is enabled, and anon/authenticated/PUBLIC client grants are revoked. The Flask server must connect as their owner. Do not add browser access policies just to silence the informational no-policy advisor: denying browser Data API access is intentional. The table-owner connection stays server-side.

## Integration status

Application code and render.yaml are proposed on feature/supabase-render-demo for review. GitHub access has been restored. The application has not been merged or deployed publicly.

An existing feature/flask-foundation branch has a different email-login/schema implementation. Leave that work untouched. This package is the username-login demo reviewed in this chat. Create or inspect a separate review branch from main, preserve the other branch, and reconcile the implementations with the team before merging. Never apply one branch's migrations to the other's database.

## Required secrets

Set these in Render's private Environment settings, never in Git:

- DATABASE_URL: Supabase Connect → Session pooler, port 5432, with the real database password. ClubHub normalizes postgres:// and postgresql:// to psycopg. Passwords containing URL special characters must be percent-encoded. Prefer the session pooler for IPv4 compatibility. Do not use a publishable API key as a database password.
- SECRET_KEY: Render generates a stable random value through render.yaml. Preserve it across deploys so sessions remain valid.
- INITIAL_OFFICER_PASSWORD / INITIAL_MEMBER_PASSWORD: unique 16+ character passwords for the initial hosted demonstration accounts. Do not use the public local-preview password.

The tools used to create the Supabase project do not return its database password. Configure that secret in the provider dashboards; do not paste it into chat. If it must be reset, the account owner should complete that credential change themselves.

Hosted demo usernames are officer and member. Bootstrap creates missing accounts in one transaction and never resets an existing password. Once accounts exist, set BOOTSTRAP_DEMO_ACCOUNTS=false and remove the INITIAL_* password variables.

## Deploy after code review

1. Review feature/supabase-render-demo in BigFergie82/club-hub; repository access is connected.
2. Review the separate feature branch and merge the agreed implementation to main after a teammate reviews it.
3. In Render's confirmed Malcolm's workspace, create a Blueprint from the repository's render.yaml. Complete GitHub authorization for the private repository if needed.
4. Review the Free web service configuration and supply required private secrets. Region virginia is near the selected Supabase us-east-1 database.
5. Apply the Blueprint. Build installs requirements.txt. Startup runs forward Alembic migrations, optionally bootstraps demo accounts, then execs Gunicorn bound to 0.0.0.0:$PORT. Free services have no pre-deploy hook, so this demo intentionally runs one web instance and one Gunicorn worker.
6. Verify deploy reaches live, /healthz returns 200, and the public HTTPS URL supports login → event creation → member RSVP → officer attendance. Verify new-session persistence and an app restart.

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
- Full app-to-Supabase HTTP verification remains pending the secret connection configuration and source integration.

Official references:
- https://supabase.com/docs/guides/database/connecting-to-postgres
- https://supabase.com/docs/guides/api/securing-your-api
- https://render.com/docs/deploy-flask
- https://render.com/docs/blueprint-spec
