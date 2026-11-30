# Authentication and API security assessment — v1.0.5

Scope: original frontend snapshot and managed local copy. No hosted requests or mutations are performed by this release. The owner implements fixes. The previous findings register remains unchanged to preserve any user-added evidence.

## Evidence and priorities

- BUG-001 / AUTH-002–004: original `app.js` consumes credential-bearing preview URL parameters, stores the query string in `elite-link`, and restarts authentication after sign-out. Earlier hosted UI testing confirmed preview logout reauthentication; ordinary logout worked. Treat as high priority; replace reusable credential links with short-lived single-use mechanisms and clear legacy storage. Avoid credential-bearing URLs and shortcuts; assess prior exposure and rotate affected credentials with owner approval.
- AUTH-005: password recovery uses Supabase SDK. Provider recovery configuration, redirect allowlist, token lifetime and revocation remain unverified.
- API-003: client role checks are not a server-side boundary. Direct Supabase calls require independent grants, RLS and field restrictions. Anonymous key exposure is expected; privileged keys must never be shipped to clients.
- API-004: obtain definitions and grants for `answer_query`, `my_payments`, `client_items` and storage policies. Review security-definer functions, execution privileges and view security context. No RPC invoked in this release.
- WEB-001: supplied historical homepage header capture showed HSTS but did not list CSP, frame protection, nosniff, referrer policy or permissions policy. This is a snapshot, not current verification; review effective policy and other responses before assigning severity.
- WEB-002: external scripts in original HTML require supply-chain review. Local managed copy intentionally removes external dependencies.
- WEB-003: deployed file integrity cannot be inferred from browser edits. Owner should review deployment permissions, MFA, branch protections and restore process.

## API control acceptance matrix

| Operation | Required server-side control | Verification status |
|---|---|---|
| Create | Authenticated actor; authorised job; server-controlled identity and protected fields | Not verified |
| Read | Row and field permissions; cross-client and employee isolation | Not verified |
| Update | Authorised record and permitted fields; prevent role/ownership manipulation | Not verified |
| Delete | Explicit record-level permission; safe retention rules | Not verified |
| Reports/exports | Same scope as underlying data, including aggregates | Not verified |
| RPC/views | Execution grants, row scope and safe security context | Not verified |
| Storage | Authorised object read/write, signed URL lifetime, upload validation | Not verified |

For each protected operation check owner-supplied policy evidence for anonymous, invalid/expired credentials, authenticated wrong role, authenticated wrong owner and authorised role. Logout access-token expiry/revocation must be assessed against documented provider behaviour, not assumed immediate. Public resources may intentionally be anonymous. UI visibility is not proof of permissions. Do not test hosted writes, deletes, or unknown side-effecting functions. Request sanitised policy exports or isolated fixtures for any verification requiring mutations. Read-only results cannot prove that writes are denied.

## Runbook

Run on LXC 142 (single line):

```bash
cd /opt/elite && python3 -m unittest discover -s tests/security -v && python3 tools/security/security_assessment.py --source /opt/eliteapptesting/original --output /opt/eliteapptesting/evidence/security/original-assessment.json && python3 tools/security/security_assessment.py --source /opt/elite --output /opt/eliteapptesting/evidence/security/managed-assessment.json
```

Optional `--headers /path/to/existing/headers.json` accepts an already captured JSON object; no network request is made. Reports contain only fixed descriptions, line numbers, operation counts and header presence, not source excerpts or header values. Keep reports outside repositories. Review results manually; pattern matches are observations, not automatic vulnerability verdicts.
