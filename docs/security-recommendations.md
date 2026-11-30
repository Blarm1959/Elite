# Owner remediation recommendations

Recommendations only; no application changes included. Priority reflects potential impact, not proof of exploitation.

1. Replace password-bearing preview URLs with short-lived single-use invitations or normal authentication. Remove legacy stored links, prevent automatic reauthentication after logout, revoke exposed test credentials and review URL/log/referrer exposure. Test ordinary and preview sessions separately; understand access-token lifetime.
2. Enforce deny-by-default database grants and row policies for anonymous and authenticated identities; independently review views, nested relations, functions, storage and field restrictions. Ensure server derives identity from verified authentication, not submitted ownership or role fields. Confirm expected staff exceptions with owner.
3. Use transactional order creation and appropriate idempotency/uniqueness controls. Disable repeated UI submissions as supplementary protection. Define compensating cleanup for orphan uploads.
4. Review dynamic HTML/URL rendering with context-appropriate escaping, safe URL schemes and browser security headers. Review third-party dependency pinning and service worker update integrity.
5. Protect Netlify deployment and Git repository with least privilege, strong authentication and reviewable deployment controls. Static assets intended public may be readable; public readability is not write access. Verify confidential documents require access checks on the files themselves.
6. Verify upload content/size restrictions, signed URL issuance and expiry, quotas, notification validation, spreadsheet sharing and external credentials. Never embed privileged server keys in frontend code.
7. Verify backup completeness (database schema/policies, records, files and deployment configuration), restore in a separate disposable environment, and document credential rotation and recovery objectives.

## Evidence requested from owner

Sanitised schema-only export, grants and RLS policies, view/RPC definitions, storage policies, role/ownership requirements, deployment permissions and backup/restore evidence. No passwords, service-role secrets, genuine customer data or unrestricted account access required. For permission testing, use explicitly approved synthetic fixtures; retain minimal redacted evidence. No writes/deletes on hosted systems under current scope.
