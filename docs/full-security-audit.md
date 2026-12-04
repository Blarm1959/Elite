# Elite v1.2.4 — local security audit

Run on the dedicated `eliteapptesting` LXC 142 as root, with browser users signed out and no concurrent application or database maintenance. Do not run against production. No hosted service is contacted by this runner. The earlier v1.2.3 read-only results are incorporated from the newest private `audit-*/results.json`; these are historical evidence, not fresh results.

Before running, ensure the existing private database and storage backups are available. The runner uses local Docker Compose PostgreSQL and loopback HTTP, reads the existing root-only credential CSV, verifies alias configuration, and creates per-identity synthetic records in transactions. Mutations are executed under simulated `authenticated` or `anon` SQL roles with appropriate JWT claims; each probe is rolled back in an exception subtransaction and each identity's fixtures are rolled back in an outer transaction. Explicit identity values avoid consuming ordinary sequences; the answer-query RPC uses a transactionally restarted sequence. The application tables, auth.users and public sequence values are fingerprinted before and after each identity. A changed fingerprint stops further SQL probes. No parallel app use is supported. SQL probes are not proof that all HTTP mutation paths behave identically. Local login/logout tests create and revoke their own auth sessions; this may update login timestamps and auth logs. Do not expose the common password or credentials CSV.

## Run

```bash
python3 -B /opt/elite/tools/security/full_security_audit.py
```

The runner plans 911 SQL probes for the eight identities and anonymous access, plus HTTP checks and prior results. It tests all 15 tables (insert, own and peer update/delete), view writes, role escalation, ownership, financial fields, approval states, business relationships, and question-answer RPCs. HTTP checks cover anonymous bearer, invalid token, role RPCs, pricing field visibility, photo access and signing, static assets, and audit-session logout/refresh. Probes may be skipped or fail to execute due to actual schema, constraints, rate limits or environment differences.

Private results directory: `/opt/eliteapptesting/evidence/security/full-audit-<timestamp>/`. Contains incremental `results.jsonl`, final `results.json`, `results.csv`, and `report.html`. Review findings before sharing; no raw business data, passwords, JWTs or signed URLs are intentionally included. Exit 1 indicates at least one FAIL or ERROR; it does not mean the report was not generated.

PASS = observed behaviour matches the stated expectation; FAIL = behaviour contradicts it; REVIEW = missing expected access, ambiguous business rule, or potentially sensitive accessible asset; ERROR = test could not run correctly; NOT TESTED = insufficient evidence. Expectations labelled `business` are provisional and require the owner's confirmation; severity is preliminary. SQLSTATE class 23 is a constraint error, not proof of authorisation denial. Static file responses from the local nginx clone are not proof of hosted Netlify exposure. The report lists external integrations, production controls and other residual gaps explicitly. Do not infer certification or complete coverage from this tool.

## Release

Use the standard changed-files ZIP, PSTP Release -Zip, and LXC updater. No PSTP-managed version file is modified by this package. Original source, credentials, backups, evidence and actual user mappings must remain outside public Git repositories.
