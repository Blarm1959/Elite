# Elite API and database authorisation assessment

Intended release v1.0.6. Baseline: original source snapshot 30 November 2026. No changes to the application, database or hosted configuration. No live requests are made by this release.

## Acceptance criteria

Every protected API operation must validate identity and enforce operation, row and field permissions, irrespective of UI or external caller. Public login/static resources are deliberate exceptions. The public Supabase key identifies the project, not a privileged user. A frontend filter, hidden menu or demo role check does not establish server enforcement. Deny by default, least privilege, validate inputs and derive audit identity from authenticated context. Apply equivalent restrictions to joins, bulk reads, aggregates, exports, views, RPCs and storage.

## Proposed policy matrix — owner confirmation required

A = administrator; F = accounts; W = workshop; D = design; C = client. Anonymous access to business records should be denied unless the owner explicitly identifies a public resource. Administrator access is the reference role, not a vulnerability in itself. All permissions below are proposed, not measured. Default deny for operations not explicitly approved; even permitted operations require record and field checks.

| Relation | Read boundary | Mutation boundary / required review |
|---|---|---|
| profiles | Own profile; staff directory fields only as required | Role and identity fields restricted; self-service fields explicitly allowlisted |
| jobs | A/F/W/D as business requires; C assigned jobs only | A or delegated staff only |
| items | Internal staff only where required | Approved staff production stages; costing fields separately restricted |
| client_items | C assigned jobs, approved fields only | Read-only client projection; confirm view security and underlying grants |
| hours | Own entries; approved staff reporting access | Own entries subject to rules; corrections/deletions delegated explicitly |
| materials | Approved internal users | Catalogue maintenance delegated explicitly |
| orders | Own or authorised job/order scope; A/F oversight | Requester creation, approved staff status changes |
| order_lines | Parent order scope | Parent authorisation and valid references |
| issues | Authorised job; C only explicitly visible content if intended | Approved staff, visibility change restricted |
| updates | Authorised job; C only visible updates | Approved staff; server-derived author and visibility controls |
| payments | A/F; C only approved client projection | Approved finance roles; field and status transition checks |
| queries | Authorised job and intended client questions | C answer only authorised questions through approved operation |
| documents | Job access plus client visibility | Approved staff; file retrieval must enforce same boundary |
| time_off | Own details; approved calendar/reporting visibility | Own requests, delegated approvals and corrections |
| tasks | Assigned or authorised staff scope | Approved assignment and status changes |
| job_access (inferred from source comments) | Restricted membership metadata | Administrator/delegated access management only |

## API-specific review

- `my_payments`: inspect execution grants, caller identity, job membership, money visibility and projected columns; avoid trusting browser-side filtering.
- `answer_query`: inspect execution grants, caller membership, allowed fields, side effects and transaction behaviour. No hosted invocation during this review because it writes data.
- `photos`: inspect bucket visibility, object policy, signed URL issuance and expiry, and upload ownership. No hosted upload or deletion.
- `orders` and nested `order_lines`: verify that related rows inherit parent authorisation. The two separate insert calls are an atomicity concern, not proof of a permissions flaw.
- Reporting: verify underlying row and field access, including weekly hours, costing and payments; aggregation cannot bypass authorisation. No distinct reporting endpoint is established by the inspected adapter.
- The original `data.js` uses filters supplied by the UI and several `select('*')` calls. The returned fields and effective permissions depend on backend grants and policies. Neither broad selection nor absent explicit user filters proves unauthorised access.

## Evidence needed from owner

Request schema-only definitions for relevant tables, views, functions, constraints, triggers and grants; RLS enablement and policies; function ownership/security mode and execution privileges; storage bucket and object policies; authentication and token expiry configuration; intended role/record/field permissions. No production secrets, passwords or customer records are required. Ask whether an independent local replica can be supplied for mutation tests. Record the version and date of evidence.

## Status and test boundaries

All hosted authorisation cases remain NOT VERIFIED. A source observation is not a confirmed server vulnerability. Hosted writes, deletes, uploads and mutating RPC calls are prohibited by the agreed scope. Review write permissions through owner-provided policy evidence or isolated local replica; mark blocked if unavailable. No automated hosted reads are included. Do not change original application or database. Store sensitive evidence outside Git.

## Run offline

`python3 tools/security/authorisation_review.py --source /opt/eliteapptesting/original --output /opt/eliteapptesting/evidence/security/original-authorisation.json`

The tool identifies literal Supabase adapter calls, nested order-line reads and required controls. It does not parse arbitrary JavaScript, infer effective server grants or report a pass/fail security verdict. Unknown/dynamic calls require manual review. Reports contain identifiers and line numbers, not raw source or credential values.
