# Elite v1.1.6 — combined Phase 2 verification

This release combines the planned v1.1.2–v1.1.6 work and includes interim report generation. No application changes. Read-only hosted review only. Do not create, change or delete records, upload files, send notifications, request password resets, invoke mutating functions or test service disruption. Normal authorised sign-in/sign-out is permitted within agreed scope; these may create auth session/audit records. Stop on unexpected private data or writes. The managed demo is not a hosted security boundary.

## One testing session

1. Run all unit tests and generate the initial combined register (commands below). The existing v1.1.0 hosted evidence is imported without another request. The v1.1.1 anonymous browser results are imported if already recorded. No automatic pass is assigned to other controls.
2. On Windows use fresh private browser windows, bare application URL, and only owner-approved accounts. Verify login screen, absent protected navigation, normal login/logout, refresh after logout, and whether separate private sessions retain independent identities. For preview logout use only the existing authorised link, do not paste it into evidence; close all private windows afterwards. Do not perform recovery/reset. Record observed unexpected behaviour if it occurs. Do not claim session token revocation solely from UI logout.
3. Client isolation: obtain two authorised synthetic client accounts mapped to distinct nonshared jobs and expected visible fields from owner. In separate sessions inspect normal read-only views, including assigned job positive control, internal-only content, payments and document visibility. Do not guess identifiers or open unrelated records. If distinct fixtures unavailable, mark blocked. Staff isolation: obtain approved role matrix and synthetic staff accounts; inspect normal read-only views of jobs, hours, leave, tasks, finance and admin navigation. Shared staff information may be legitimate. Do not click any control that writes, even if testing denial.
4. Owner evidence: request redacted schema-only SQL, relation grants, RLS policies, view definitions, RPC definitions/grants, role/field rules, storage policies, deployment permissions, integration sharing and restoration results. Review all 15 relations and job_access, nested order_lines, my_payments and answer_query. Require actual approved positive and negative synthetic read evidence before calling runtime isolation verified; no direct database probing is included here. For write denial, duplicate submission, injection and recovery use only a disposable isolated replica or owner-provided evidence; policy review is not runtime verification. If evidence absent, mark blocked or not tested.
5. Record observations interactively. For every case retain supporting evidence separately in private local storage: date, role alias, fixture alias, expected result approved by owner, actual result, sanitised screenshot or owner evidence reference, and limitations. No credentials, raw personal records, tokens or query strings. The register intentionally stores only fixed observation categories and timestamps. N/A requires owner approval. An observed expected result applies only to that check and evidence type. Enter retains prior result, q saves and exits; interrupted session retains previously saved answers. Rerun to continue.
6. Generate interim Markdown/JSON report automatically. Review historical BUG-001 and BUG-003, header evidence and current observations before issuing final report to owner. Outstanding tests must remain visible. Do not claim a complete penetration test or certification.

## LXC 142 commands

Initial combined run (no hosted requests):

```bash
cd /opt/elite && python3 -m unittest discover -s tests/security -v && python3 tools/security/phase2_review.py --evidence /opt/eliteapptesting/evidence/security
```

Record all remaining observations and regenerate report:

```bash
cd /opt/elite && python3 tools/security/phase2_review.py --evidence /opt/eliteapptesting/evidence/security --record
```

Outputs: phase2-register.json, phase2-assessment.json, phase2-assessment.md in existing evidence directory. Private file mode 0600. Keep outside Git. Existing evidence reports are unchanged. The report imports the previously captured static assessment, not a new verification. See prior security scope, test plan and initial report for detailed requirements and findings. The 37 grouped cases are an operator checklist, not a substitute for per-operation fixture evidence or full policy analysis.
