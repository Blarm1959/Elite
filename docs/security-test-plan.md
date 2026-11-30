# Elite security test plan

This is a specification, not an executable hosted attack suite. No hosted tests are performed by the inventory tool. Hosted checks are strictly read-only and bounded; write, delete, upload and mutating RPC tests are restricted to an isolated local replica or reviewed through policy definitions. No hosted changes even to synthetic fixtures. Expected outcomes below are proposed security requirements, not claims about existing controls.

| ID | Area | Expected security property |
|---|---|---|
| API-001 | Anonymous requests | Protected operations deny access without a valid user identity |
| API-002 | Invalid token | Invalid identity cannot gain protected access |
| API-003 | Expired token | Expired identity cannot gain protected access |
| API-004 | Logout | UI does not silently reauthenticate; session behaviour matches documented token lifecycle |
| API-005 | CRUD | Each create/read/update/delete respects role, row and field rules |
| API-006 | Employee isolation | Employees cannot read or alter other employees' restricted records |
| API-007 | Role changes | Non-admin cannot elevate own or others' privileges |
| API-008 | Reports | Aggregates, totals and filters expose only permitted information |
| API-009 | Exports | Export and bulk retrieval respect same authorisation as individual reads |
| API-010 | Protected fields | Identity, role, job ownership, financial and approval fields cannot be forged |
| API-011 | RPC | Functions enforce caller identity, input and row/field policy |
| API-012 | Views | Views do not bypass base-table access policy |
| API-013 | Storage | Read, write, replacement and deletion respect job and role policy |
| API-014 | Secrets | No privileged key, password or deployment credential exposed in frontend |
| API-015 | Rate limiting | Document safeguards and owner-approved resilience evidence; no load tests |
| API-016 | Constraints | Invalid data and invalid state transitions rejected server-side |
| API-017 | UI/API parity | Direct callers get no more access than equivalent authenticated UI identity |
| API-018 | Audit | Significant changes attributable; ordinary users cannot alter audit records |
| AUTHZ-001 | Client isolation | Client A cannot read client B's nonshared jobs |
| AUTHZ-002 | Client isolation | Client A cannot edit client B's nonshared jobs |
| AUTHZ-003 | Financial privacy | Client cannot read internal costing or notes |
| AUTHZ-004 | Financial integrity | Client cannot modify amount, invoice or payment state |
| AUTHZ-005 | Updates | Internal-only updates remain private |
| AUTHZ-006 | Production | Client cannot change production stages |
| AUTHZ-007 | Timesheets | Employee cannot alter another employee's hours absent explicit permission |
| AUTHZ-008 | Timesheets | Employee cannot delete another employee's hours absent explicit permission |
| AUTHZ-009 | Identity | Employee cannot impersonate another employee |
| AUTHZ-010 | Leave | Employee cannot alter another person's leave absent explicit permission |
| AUTHZ-011 | Finance | Non-finance employees cannot access restricted financial fields |
| AUTHZ-012 | Privileges | Non-admin cannot become administrator |
| AUTHZ-013 | Job access | User cannot self-grant access to unrelated jobs |
| AUTHZ-014 | Media | Restricted drawings and photos remain restricted |
| AUTHZ-015 | Attribution | Server binds actor identity to authenticated caller |
| INT-001 | Branding | Unprivileged users cannot persistently change logo or headers for other users |
| INT-002 | Deployment | Application code and static assets cannot be overwritten by ordinary callers |
| INT-003 | Content | User content is rendered as data and cannot execute or alter another user's UI |
| INT-004 | Orders | Duplicate submissions and partial writes do not compromise data integrity |
| INT-005 | Recovery | Owner can restore code, data and configuration from verified backups |
| AUTH-001 | Preview links | Credential-bearing links do not defeat sign-out or leak credentials |
| AUTH-002 | Sessions | Account switching and recovery respect identity boundaries |
| EXT-001 | Integrations | Materials sheet and notifications expose no unauthorised data or operations |

## Role/operation matrix to confirm

| Resource | Anonymous | Client | Workshop/design | Accounts | Admin |
|---|---|---|---|---|---|
| Profiles | Deny protected fields | Own permitted fields | Own and approved directory fields | Approved fields | Admin policy |
| Jobs/items | Deny | Assigned only, client-safe fields | Business-authorised jobs | Business-authorised jobs | Admin policy |
| Hours/leave | Deny | Deny | Own writes; approved shared read | Approved reporting; writes confirm | Admin policy |
| Payments | Deny | Assigned and enabled subset, read only | Deny restricted finance | Approved finance actions | Admin policy |
| Queries/updates/documents | Deny protected content | Assigned, visible content; own authorised answer | Approved work actions | Approved work actions | Admin policy |
| Roles/job access | Deny | No self-grant | No self-grant | No self-grant | Admin policy |

Admin in application is not equivalent to a database owner or service-role key. Confirm any legitimate shared employee calendar, directory and job visibility before classifying a result as a defect.

## Coverage inventory
Source adapter includes profiles, jobs, items, client_items, hours, materials, orders, order_lines, issues, updates, payments, queries, documents, time_off, tasks; job_access mentioned in source; RPC my_payments and answer_query; photos bucket. Reports are assembled in frontend from data methods; authorisation of underlying reads is still essential. The offline scanner identifies literal calls; dynamic calls and actual server schema require manual review.

## Test method
For each test record mode, version, role, fixture identifiers (non-sensitive aliases), expected outcome, actual outcome, minimal sanitised evidence, cleanup and status. Compare permitted baseline with denied case. For reports inspect both response scope and rendered totals. A successful HTTP status is not proof of unauthorised access; verify returned data or approved fixture state. A denied UI action is not proof of server enforcement. Mark hosted write tests BLOCKED unless verified by policy review; distinguish policy evidence from runtime verification. Do not treat a demo-only result as a hosted finding.
