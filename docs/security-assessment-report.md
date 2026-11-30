# Elite Workshop — initial security assessment

**Status:** preliminary, offline review completed through v1.0.9; proposed v1.0.10 consolidation. Not a completed penetration test or security certification. Confidential — owner and authorised reviewer only.

## Scope and evidence

Original deployed frontend snapshot from 30 November 2026, managed isolated copy on LXC 142, earlier manually observed preview-account behaviour and reported offline tool outputs. No new hosted requests or modifications in this release. Existing test database backups are reported by the reviewer; restore success not independently verified. The current rules prohibit hosted application and database changes. Earlier UI tests predate this restriction and included controlled submissions. Do not repeat those writes.

The browser communicates directly with Supabase; frontend role checks are not a security boundary. Netlify hosts the frontend; Google Sheets, notifications, documents and storage are additional boundaries. The local demo adapter is not an equivalent security implementation.

## Findings

| ID | Evidence classification | Provisional priority | Finding and impact |
|---|---|---|---|
| BUG-001 | Earlier manually confirmed | High | Preview-link sign-out can reauthenticate. Normal login/logout reportedly worked. URL credentials and stored link can undermine intended logout. |
| OBS-001 / AUTH-002,003,006 | Source confirmed; exposure impact not independently measured | High | Password-bearing preview links, browser storage and shortcut construction create credential disclosure risk. Group with BUG-001 for remediation rather than double-counting. |
| BUG-003 | Earlier manually confirmed | Medium | Rapid duplicate progress submission produced two entries; single submission produced one. Other write paths not verified. |
| WEB-001 | Historical response capture | Medium review | CSP, X-Frame-Options, nosniff, Referrer-Policy and Permissions-Policy not observed; HSTS present. Effective protection and current headers not verified. |
| OBS-002 | Source confirmed; failure outcome unverified | Medium potential | Order header and lines written separately; partial writes may leave inconsistent orders. |
| OBS-004 | Source confirmed; failure outcome unverified | Low/medium potential | Photo upload precedes record insertion; orphan handling unverified. |
| INT-007–009,015 | Source indicators only | High potential | Dynamic HTML and URLs require context-sensitive review. Existing escaping is positive but not proof of safety. |
| OBS-003 / API-003 | Unverified control | Critical if absent | Server-side row, operation and field authorisation is essential; no actual RLS, grants or RPC bodies reviewed. Not evidence of missing security. |
| STO / EXT / REC | Unverified controls | High potential | Document access, photo policies, external sharing, form abuse protections and recovery must be verified. |

Public frontend keys are not inherently secrets. No privileged key exposure is established by a terminology match. No persistent logo/header manipulation or cross-user data breach has been demonstrated. No actual database write/delete authorisation has been verified.

## Offline results reported by LXC

20 tool unit tests passed through v1.0.9; these validate tools only. 190 original / 188 managed literal references; 10 / 6 source observations; 31 relation references across 15 relations, two RPC and two storage operation references in each. Six identical files, three changed for isolation, one intentionally absent service worker. All 16 cross-user scenarios and four recovery controls remain unverified. The new consolidation tool reads 11 local evidence reports and reports counts without raw values. It does not certify authenticity or rerun hosted checks.

## Conclusion

Prioritise removal of password-bearing links and reliable logout, then owner review of actual database policies and deployment permissions. Current evidence is insufficient to declare the application safe against anonymous attackers or malicious clients/employees. The owner implements changes; the reviewer documents and retests within agreed scope.
