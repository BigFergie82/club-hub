# Interface cleanup

Requested December 7, 2026. Scope: the shared navigation and visual system, dashboard, club selection/setup/roster, event browsing and forms, invitations, account settings, and sign-in/registration. Keep the Flask/Jinja stack, existing green identity, server permissions, club isolation, and confirmation flows.

This affects shared navigation/forms (Hiu), dashboard and scoped read queries (Malcolm), event/attendance presentation (Sean), and expense presentation (Maximus). Changes build on the membership branch; do not duplicate or replace its migration.

## Implementation direction

- Use a desktop sidebar with active navigation, a clear selected-club control, and a compact accessible mobile menu.
- Replace oversized headings, repeated eyebrow labels and scattered filled buttons with a consistent type/spacing/color system and one main action per view.
- Keep club membership metadata visible, distinguish the selected club, and shorten the path to switching clubs.
- Put upcoming events and unanswered responses on the dashboard; retain officer-only expense information.
- Group form fields, explain inputs before errors, and keep submit/cancel actions together. Use progressive disclosure for less frequent account security tasks, opening sections that contain errors.
- Keep native links, forms, details and buttons; add a skip link, visible keyboard focus, labeled controls, plain recovery messages, and readable mobile layouts.
- Provide optional copy controls for invitation details with visible success/failure feedback. All core workflows remain usable without JavaScript.

## Verification boundary

Review all six Better Interface domains (accessibility, layout, writing, typography, colors, polish) against rendered screens and source. Verify desktop and 320/390px layouts, keyboard navigation, empty/validation states, member/officer visibility and existing workflows. Record measured contrast and checks actually completed below. Screen-reader device testing and uninspected states must be identified explicitly.

## Scope and coverage

Stack: Flask/Jinja, native HTML controls, shared CSS tokens and a small progressive-enhancement script. Repository conventions read: AGENTS.md, CONTRIBUTING.md, README.md, docs/DECISIONS.md and docs/MULTI_CLUB.md. This is a screen/flow improvement, not a separate audit of a named PR. Source and browser inspection cover the shared shell, dashboard, clubs, roster, event discovery/create/detail/attendance, invitations, account settings, sign-in/signup, and officer expense entry/empty history. Club setup was checked in the browser; joining as a new member remains covered by the application tests and source inspection.

| Domain | Evidence inspected | Result |
| --- | --- | --- |
| Accessibility | Native controls and AX names, form labels, skip link, Enter/Escape menu operation and restored focus, invalid-field focus, status feedback, reduced-motion and forced-color CSS | Fixed form focus and navigation issues; no observed blocker in inspected flows |
| Layout | Rendered desktop at 1280px and mobile at 390/320px; form grouping, roster actions, empty states and error recovery | No observed clipped control; roster and signup had no page overflow at 320px |
| Writing | Labels, form hints, empty states, membership scope wording, invitation expiry and access recovery | Shorter, consistent actions with explicit recovery paths |
| Typography | Rendered headings/labels, 16px mobile fields, source type/weight scale, full values and tabular counts | Clear in inspected states; no hidden essential text |
| Colors | Opaque rendered pairs on account screen plus declared semantic pairs below | Measured normal-text pairs pass 4.5:1; focus colors account for the dark auth panel |
| UI polish | Active navigation, shared controls, Lucide symbols, card/grid spacing, pending-submit and copy feedback | Consistent states; dashboard stat alignment verified from rendered bounds |

## Findings addressed

Locations below refer to the final implementation; the Before column describes the original screen/source inspected for this task.

| Severity | Domain | Location | Before | After | Why |
| --- | --- | --- | --- | --- | --- |
| MEDIUM | Layout | clubhub/templates/base.html:17; clubhub/static/style.css:61 | One wrapping header held every destination, sign-out and a repeated club banner | Sidebar, current-club disclosure, active navigation and compact mobile Menu | Keeps orientation and navigation predictable as the screen narrows |
| MEDIUM | Accessibility | clubhub/templates/_forms.html:1; clubhub/static/app.js:49 | Server validation returned the form without moving focus to its error | Shared labeled fields/descriptions; first invalid field receives focus | Keyboard users can find and correct the field without searching the page |
| MEDIUM | Layout | clubhub/templates/account/settings.html:8 | Profile, password and recovery were all expanded, with repeated password fields far down the page | Profile stays visible; native expandable security sections open automatically on error | Keeps routine profile editing short while preserving access to security tasks |
| MEDIUM | Writing | clubhub/templates/error.html:4; clubhub/__init__.py:88 | Standard framework access/error pages did not provide a club-specific recovery link | Plain explanations and a route back to clubs or sign-in | Gives users an actionable next step after an error |

## Verification

- PostgreSQL 16.15 full suite: **89 passed**. SQLite full suite: **85 passed, 4 PostgreSQL-only checks skipped**. Tests include the original membership/security workflows and new whole-club dashboard counts, event search and response filters. No schema migration was added.
- Browser: native event form rejected `25:00`, retained other inputs, marked/focused `start_time`, then saved successfully after correction. RSVP saved and officer attendance showed one attending response. Invitation copy displayed `Join link copied.` Inline club switching changed officer/member controls correctly. Member expense access displayed the recovery page.
- Desktop dashboard stat cards shared the same top bound; expense total rendered at 32px. At 390px, event fields rendered at 16px and the menu worked with Enter/Escape, returning focus to Menu. The skip link focused `main-content`.
- At 320px, roster table width matched its container (263px); no main-content element extended beyond the viewport. Signup width matched the viewport and every input had a bound label. Desktop login and mobile signup were visually inspected.
- Rendered account text pairs measured at least **5.64:1**. Source pair calculations: primary text on white **13.99:1**, muted text on white **6.37:1**, white on primary green **7.23:1**, danger text on its soft surface **6.67:1**, input border on white **3.88:1**, white focus on the dark auth surface **12.29:1**. Treat these as specific pair checks, not a full WCAG certification.
- `python -m compileall -q clubhub`, `node --check clubhub/static/app.js` and `git diff --check` passed. Source checks confirmed visible focus rules, no weight above 600, explicit transition properties and reduced-motion guards. Lucide assets were vendored from the integrity-verified npm package with upstream license notices.
- **Not verified:** actual screen-reader device output, 200% browser zoom (the available shortcut did not change the zoom), RTL/pseudo-localization, OS forced-color/reduced-motion emulation, a full third-party accessibility audit, clipboard-denied fallback and slow-network pending states. JavaScript-free navigation/forms were inspected in source rather than a separate browser session. Existing migration get_engine deprecation warnings remain.

## Verdict

**Approve for the inspected scope.** No observed HIGH finding remains in the checked flows. The unverified environments/states above remain follow-up coverage, not claims of approval for those environments. Teammate review is required before merging. This change is based on the multi-club branch and must follow that feature into main.
