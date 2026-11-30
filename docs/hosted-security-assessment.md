# v1.1.0 — Public hosted security assessment

Scope: authorised public static assets at `https://elite-workshop.netlify.app` only. No database endpoints, authentication, forms, external services, writes or discovery. The default is dry-run; `--execute` explicitly enables ten or fewer HTTPS GET requests, spaced at least one second apart after each response. TLS validation is enabled; redirects and environment proxies are disabled. Stop on 401/403/429/503 or network/TLS errors. The per-operation socket timeout is 10 seconds (not an absolute run deadline), with a 4 MiB response body cap per file. No retries. Run once, not continuously.

## Evidence

Use the v1.0.8 integrity-baseline.json. The root response is compared to the original index.html snapshot. Record UTC timestamps, status, byte count, SHA-256 and selected header presence. No body text, raw headers, cookies, redirect destinations, passwords or keys are written. A changed hash requires owner confirmation of the deployed revision; a matching hash does not prove deployment access controls. Header presence is not a policy-quality assessment. A non-200 or missing baseline is inconclusive. A 200 may also be a fallback HTML page.

## Commands (LXC 142)

Dry run:

```bash
cd /opt/elite && python3 tools/security/hosted_review.py --baseline /opt/eliteapptesting/evidence/security/integrity-baseline.json --output /opt/eliteapptesting/evidence/security/hosted-assessment.json
```

After confirming the existing authorisation covers these public resources, repeat with `--execute`. Keep evidence outside the repository. Existing reports remain unchanged; the named output is replaced on subsequent runs. No actual hosted checks are performed during package construction.

## Outstanding work

Review public configuration classification offline with the owner; public identifiers are not proof of privileged access. Independently assess authentication, database grants/RLS, storage policies, deployment permissions and backup restoration using owner-provided evidence or an isolated replica. Do not infer those controls from static responses. No application fixes are included.
