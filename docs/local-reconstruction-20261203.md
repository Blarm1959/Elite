# Elite local reconstruction — 3 December 2026

## Scope and status
Authorised local security assessment. Hosted systems are read-only for acquisition; no hosted deployment, database or credentials were changed. Preserve original application behaviour and record isolation changes separately. Authentication success is not proof of authorisation.

## Acquisition and verification
- Hosted application database: 15 tables, 133 application rows, 16 users, 13 sequences, 39 application RLS policies, nine functions, four application triggers, one client view. Imported records compared successfully before commit. Original UUIDs and role assignments preserved; independent local passwords and email identities created. All 16 password grants passed and returned matching UUIDs.
- Storage: two private-bucket JPEG objects restored through local Storage API; both 2,685,713 bytes and identical SHA-256, with both original filenames retained. Two original storage policies installed. Object IDs, timestamps and owner metadata differ. Access enforcement not yet tested.
- Netlify: published 2 December deployment; 42 files in both archives, three directory entries, 11,444,902 uncompressed bytes. Both archives passed integrity checks; all 42 contents identical, one PDF filename case difference. Source and deployed archives retained unchanged. Earlier capture differs in app.js, index.html and sw.js.
- Acquisition procedure: Deploys > published production deploy > Options > Download deployed files > wait for Click to download files > click; then Options > Download source code. Keep both archives separately.
- Database export procedure: authorised read-only SQL editor export to single CSV JSON field; preserve raw export privately, validate counts, transfer by SSH. Schema installed transactionally; first importer failed on auth.users ownership and rolled back; corrected importer uses original auth trigger and restores profile values. Do not run synthetic seed.

## Local operation
- Dedicated local container, PostgreSQL 17, Supabase Docker Compose, Nginx, SSH. Existing sites preserved. Gateway and reconstructed site bind loopback only. Browser connects via SSH tunnel. API proxy restricted to auth/rest/storage routes.
- Windows PowerShell: `ssh -o ExitOnForwardFailure=yes -N -L 127.0.0.1:8143:127.0.0.1:8143 elite`
- Browser: http://localhost:8143/ in a separate private window. Leave tunnel running. In DevTools Network select All, Disable cache, Keep log, Domain column.
- Working copy only: local anonymous key and URL; blank spreadsheet ID; Supabase JS 2.45.4 served locally; Google Fonts temporarily omitted. Original app.js, data.js and sw.js unchanged. CSP blocks external subresources and service workers; external navigation links still require care. Netlify notification hostname check bypasses notification locally. Do not open hosted approval links during local testing.
- Phone authentication disabled; SMTP directed to container loopback. Local authentication settings and API URL settings not fully equivalent to hosted configuration. No hosted tokens or password hashes imported.
- Initial page load: nine local HTTP 200 requests. Administrator login and dashboard successful; visible API traffic local. Accounts, design, team and client UI tests pending. No claim of full network isolation or authorisation enforcement yet.

## Local test account convenience — v1.2.2
Eight aliases: admin, accounts, design1, design2, team1, team2, client1, client2. All 16 original accounts retained. Preview accounts are first; second design/team users selected deterministically by UUID, second client selected with nonempty disjoint job assignments. Actual mappings generated privately on LXC, not published. Full emails continue to work. Only working-copy login form and config are modified; original archives and API authorisation remain untouched. Shared password chosen interactively, stored in Bitwarden by operator; no password in Git. Direct local password hash update uses a transaction, preserves IDs/roles/business data, updates root-only credentials CSV, retains private old CSV backup, verifies 16 local password grants. Existing sessions are not explicitly revoked; sign out and use fresh browser sessions. Shared passwords are for this isolated replica only, not representative of production authentication or password-strength tests. Do not publish passwords, keys, names, mappings, original data, archives, dumps, photos or private logs.

## Next steps
1. Test remaining four role interfaces with local credentials, sign out between roles, capture local network evidence.
2. Obtain authorised offline spreadsheet data and assess drawing-approval dependency; no live notification or approval tests.
3. Verify local URL handling, storage access and full browser isolation. Document local isolation controls separately from original security controls.
4. Create complete recovery package including configuration, database, storage binaries, source archives and restoration utilities, securely outside Git. Test restoration separately.
5. Undertake controlled local authorisation and integrity tests, distinguishing observed failures from static review findings. No hosted mutation.
