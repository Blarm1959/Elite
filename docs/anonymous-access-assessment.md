# Elite v1.1.1 — Anonymous access assessment

Scope: authorised, non-destructive review. No hosted writes, credential guessing, record enumeration, form submissions, or database RPC calls. The tool is offline and records only fixed observation categories and source line references.

## Browser verification

1. Close all private browser windows, then open a new private window. Use the bare approved application address, without preview credentials or an existing session. Observe whether the sign-in screen appears and no protected content is displayed.
2. Review normal unauthenticated navigation. If private content appears, stop and record only the fact, not the content. Do not sign in or submit anything in this check.
3. Record each observation using `--login` and `--navigation` with `LOGIN REQUIRED`, `UNEXPECTED CONTENT`, or `NOT TESTED`. A browser result is operator-supplied and does not verify database enforcement. Keep screenshots (if needed) private and redact sensitive values.

## Owner-provided evidence required

| Case | Evidence required |
|---|---|
| ANON-003 | Owner confirms key type and intended public configuration; never send secrets |
| ANON-004–007 | Redacted schema, grants, RLS policies and view definitions for relevant relations, including the anonymous role |
| ANON-008 | Storage bucket visibility, object policies and document hosting permissions |
| ANON-009 | Anonymous insert/update/delete grants and policies; verify in isolated replica if necessary |
| ANON-010 | Role grants, administrative access controls and function execution grants/definitions |
| ANON-011 | Owner confirms that embedded demo records are synthetic or explicitly approved for public distribution |

The original data.js contains a demo store with business-shaped seed data. Since the hosted file matched the downloaded original in v1.1.0, this deserves classification by the owner even if the sign-in screen prevents UI access. Do not reproduce the embedded records in reports. The public Supabase anon key is not a privileged credential merely because it is visible.

The register does not directly contact Supabase, retrieve records, or prove denial. Missing evidence remains NOT VERIFIED. Keep generated reports outside GitHub.
