# Elite penetration test — scope and rules

Baseline: original frontend snapshot 30 November 2026; managed demo v1.0.2; architecture documentation v1.0.3. Intended foundation release v1.0.4.

## Mission
Identify, reproduce, evidence and document security defects; recommend remediation and retest after the owner fixes them. Functional acceptance testing is handled separately. Do not change the application to conceal or fix findings.

The user reports that the application owner requested penetration testing, that the hosted dataset is test-only, and that source and database copies exist for restoration. The supplied preview accounts are authorised for testing. Exact hosted project identifiers, test window, account-to-job mapping, backup restoration evidence and read-only test boundaries should be recorded with the owner before active hosted testing. Do not infer authorisation for unrelated infrastructure, accounts, integrations or third-party services.

## Boundaries
- Local laboratory: LXC 142, port 8142, managed demo; port 80 preserved as comparison. Offline analysis is permitted. Demo data and authentication are not server security controls.
- Hosted: owner-designated Netlify site and associated Supabase test project only; start with read-only, bounded checks. No hosted writes, including synthetic or reversible changes: no create, update, delete, upload, reset or mutating RPC calls. Assess write permissions through source and policy review or an isolated local replica only. No disruption, load testing or attacks on hosting providers. Coordinate with other testers.
- Authentication perspectives: anonymous, client A/B (different jobs), workshop A/B, design A/B, accounts, administrator as reference. Admin privileges are not automatically a defect; actual business permissions must be confirmed with owner.
- Do not collect unrelated customer data or retain credentials, tokens, raw headers, URL query strings or unredacted personal records in Git. Keep sensitive evidence under `/opt/eliteapptesting/evidence/security/` with restricted permissions. Share only sanitised results with owner.
- Stop on unexpected access to real data, unexpected write, outage, or scope ambiguity; record minimal evidence and notify owner. Any restoration is the owner’s responsibility.

## Security acceptance criteria
Deny by default; least privilege; server-side identity and operation/row/field authorisation; consistent policy for UI and direct API callers; input and constraint validation; auditable significant changes; recoverability. Authentication alone is not sufficient. Every protected API operation must enforce policy, whether invoked from the app, an external caller or another service. Public endpoints (login, public static assets) are deliberate exceptions, not unrestricted access to protected data. Supabase public API key is not a privileged user credential. RLS, grants, views, RPC execution privileges, storage policies and any privileged service-side logic must all be considered. A valid access token can remain valid until expiry after logout depending on revocation design; assess expected behaviour rather than assuming immediate invalidation.

## Evidence and completion
Classify each test as NOT RUN, PASS, FAIL, BLOCKED or NOT APPLICABLE. Label static observations, demo-only observations and hosted verified findings separately. A finite test cannot guarantee security. Keep application changes out of this release. See [test plan](security-test-plan.md) and [findings](security-findings.md).
