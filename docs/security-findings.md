# Elite security findings register

Foundation v1.0.4. No new hosted requests have been made for this release.

| ID | Finding | Evidence status | Provisional severity | State |
|---|---|---|---|---|
| BUG-001 | Preview-link logout can reauthenticate | Earlier hosted UI observation plus original app.js start/sign-out logic | High (credential/session exposure context dependent) | Open |
| BUG-003 | Duplicate progress update on rapid double submission | Earlier controlled hosted UI observation | Medium (integrity) | Open |
| OBS-001 | Credential-bearing URL retained in browser storage | Static source observation; extent of exposure not assessed | High potential | Review |
| OBS-002 | Order header and lines inserted separately | Static source observation; actual database atomicity not verified | Medium potential | Review |
| OBS-003 | Client-side role checks and direct database interface | Architectural observation; not proof of missing RLS | Unrated | Blocked pending hosted policy evidence |
| OBS-004 | Photo upload precedes associated record insert | Static source observation; orphan handling not verified | Low/Medium potential | Review |

BUG-001: prior preview-link sign-out attempts returned to an authenticated view; ordinary email/password logout reportedly worked. Source uses URL parameters in start(), retains elite-link in localStorage and invokes start() after signOut(). Recommend removing password-bearing links, clearing legacy stored credentials and reviewing session lifecycle. Do not reproduce credentials in reports.

BUG-003: earlier controlled single submission created one progress update; rapid double submission created two. Recommend in-flight guard and server-side idempotency where appropriate. Other write workflows not yet tested; do not extrapolate as confirmed.

OBS-002: makeSupabaseDB.addOrder inserts header then lines. Confirm whether server-side transaction/cleanup exists. OBS-004: addIssue/addUpdate upload before insertion; confirm cleanup. OBS-003: obtain actual grants, RLS, view definitions and RPC bodies before conclusions.

## Finding template
ID, title, severity and rationale, environment/version, date, actor/role, owner-approved fixture, expected policy, observed behaviour, reproducibility, evidence location (sanitised), impact, remediation recommendation, cleanup, owner response, retest status. Never include live passwords or tokens.
