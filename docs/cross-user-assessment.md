# Cross-user authorisation assessment

Scope: Elite hosted test application review, strictly non-destructive. No hosted application or database modifications, no mutating RPCs, no upload/deletion, no bulk collection. The v1.0.7 tool works offline and does not authenticate or make HTTP requests. Administrator access is intentionally broader but must still be explicitly authorised and audited.

## Expected boundaries

The generated matrix covers sixteen proposed cases, including anonymous access, client-to-client isolation, employee ownership, financial data, identity and role changes, job membership, internal content visibility, reporting, direct versus UI API access, protected fields, parent/child relations, RPCs, leave/tasks, photographs and admin scope. Confirm intended cross-staff reading, reporting and delegated permissions with the owner before assigning a finding. A client may be allowed to see multiple assigned jobs, but not unrelated jobs. An employee may legitimately read shared job data; this is not automatically a defect.

## Evidence and classification

All sixteen cases begin NOT VERIFIED. Source patterns indicate areas to review, not proof of missing controls. A UI guard is not a server boundary; demo storage is not the hosted database. Missing pattern matches do not prove a control is absent. The report includes file hashes and source line numbers, not literal source snippets or credential values. Keep reports outside Git and avoid storing customer data.

Ask the owner for redacted schema-only SQL, grants, RLS policies, view definitions (including execution security), RPC definitions and grants, storage policies, and an intended role/ownership matrix. Use separate synthetic test identities and owner-approved fixtures to validate read isolation; use a disposable replica for mutation verification if the owner wishes. A read denial alone cannot prove write denial. Empty results can reflect absent records or filtering, and are inconclusive without an authorised positive control. Do not execute answer_query on hosted data: it can mutate records. Do not attempt destructive tests against hosted systems.

For each case record expected role, fixture scope, relevant policy, observed evidence, date, status and recommendation. A confirmed finding requires reproducible evidence; otherwise record potential weakness or not verified. The current offline tool never assigns a confirmed or passed verdict.

## Run on LXC 142

```bash
cd /opt/elite && python3 -m unittest discover -s tests/security -v && python3 tools/security/cross_user_review.py --source /opt/eliteapptesting/original --output /opt/eliteapptesting/evidence/security/original-cross-user.json && python3 tools/security/cross_user_review.py --source /opt/elite --output /opt/eliteapptesting/evidence/security/managed-cross-user.json
```

The tool reads only app.js and data.js, writes a private JSON file atomically, and requires only Python standard library. Original and managed line offsets may differ. No change to application logic, release metadata or database is included.
