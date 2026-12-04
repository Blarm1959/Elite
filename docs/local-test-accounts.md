# Local test accounts (v1.2.2)

Only run on the dedicated local replica. No hosted changes. GitHub is public; real account mappings and passwords are not committed. Standard PSTP release owns version metadata.

After applying the changes ZIP, running PSTP, and updating LXC, sign out of the application and close all local browser tabs. In LXC as root:

```bash
python3 /opt/elite/tools/security/local_test_accounts.py list
python3 /opt/elite/tools/security/local_test_accounts.py install-aliases
python3 /opt/elite/tools/security/local_test_accounts.py reset-passwords
```

First command is read-only. Second generates eight aliases in the local working config and applies a narrowly scoped login-form patch from the unchanged captured app.js. It checks the expected original login form and Node syntax before writing. If the original source differs, stop and inspect rather than force a patch. Third prompts twice with hidden input, minimum eight characters, maximum 72 UTF-8 bytes. Choose a unique local-only password and save it in Bitwarden. The utility updates local auth password hashes in one database transaction and verifies each of 16 users through the loopback gateway. It does not update the hosted database or change identities, roles, job access or business records. If API checks fail after commit, the new password may already be active: inspect before retrying. Existing sessions are not revoked. Avoid repeated rapid runs (local authentication rate limits).

Credentials CSV remains root-only under `/opt/eliteapptesting/database/live-export/`. Private backups remain there. No password is placed in JS. The alias/email map is visible to browsers on the isolated replica; it is a test convenience, not an authorisation mechanism. Never deploy this modified working copy publicly.

Use http://localhost:8143/ via the established SSH tunnel. Hard refresh and use fresh sessions between roles. Aliases: admin, accounts, design1, design2, team1, team2, client1, client2. Remaining eight original accounts still authenticate by email. Client pairs must have disjoint nonempty job assignments; team/design pairs are distinct identities, but task ownership must be verified before cross-user tests. Check Network requests remain local. Preserve original UI/API testing baseline and record alias patch separately. Shared-password tests do not evaluate original password security. Only local test data may be modified in later authorised tests.

Test status: administrator original UI login passed; initial page load and dashboard requests observed local. Alias installation and common-password reset require execution on LXC; offline tests are not end-to-end confirmation. Cross-role UI and database authorisation checks remain pending.
