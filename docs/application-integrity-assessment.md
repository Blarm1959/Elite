# Application and content integrity assessment

Scope: offline source and file review only. No writes to the hosted application, database or storage. No live requests. The owner implements fixes.

## Integrity baseline

Record SHA-256 and byte length of the ten known application files in the original snapshot and managed repository. Compare them byte for byte. Expected isolation changes include configuration, HTML, notification/service-worker code, and omission of sw.js. Git line endings may also change hashes. Review each difference; do not assume tampering. Preserve the first report separately; subsequent runs can compare against it with `--baseline`. The initial snapshot is not authenticated by an owner-signed manifest. A matching hash proves only equality to that snapshot, not upstream security.

## Test matrix

| ID | Objective | Evidence needed | Current status |
|---|---|---|---|
| INT-001 | Logo replacement | Owner deployment and storage write-access policy | Not verified |
| INT-002 | Persistent header/text modification | Rendering review and deployment permissions | Not verified |
| INT-003 | HTML integrity | Trusted release manifest and deployment controls | Not verified |
| INT-004 | JavaScript integrity | Trusted release manifest and deployment controls | Not verified |
| INT-005 | CSS integrity | Trusted release manifest and deployment controls | Not verified |
| INT-006 | Configuration integrity | Deployment permissions and secret handling | Not verified |
| INT-007 | HTML rendering safety | Context-aware source review and isolated benign tests | Source review only |
| INT-008 | Stored content injection | Data provenance and isolated rendering tests | Source review only |
| INT-009 | Escaping | Verify each context, not merely helper usage | Source review only |
| INT-010 | External dependencies | Version pinning, SRI where applicable, CSP | Source review only |
| INT-011 | Service worker/cache | Original worker lifecycle and cache invalidation | Source review only |
| INT-012 | Netlify deployment integrity | Owner-side access, MFA, CI and deploy audit evidence | Not verified |
| INT-013 | Checksums | Local snapshot report | Local only |
| INT-014 | Source comparison | Local report and reviewed expected differences | Local only |
| INT-015 | Dynamic URLs | Validate permitted URL schemes/origins | Source review only |
| INT-016 | Dynamic execution | Manual source review | Source review only |

## Source observations

The original app uses template strings and innerHTML for rendering. Its esc helper encodes HTML metacharacters; this is useful, but does not by itself establish safe URL handling or safe interpolation in every context. Review dynamic link/image destinations, user-generated text, and each data-to-rendering path. A browser-local DevTools edit is not persistent application compromise. No exploitable hosted content injection is established by this inventory.

Review whether Netlify deployment is restricted to approved maintainers, whether privileged deployment credentials are protected, whether third-party dependencies are pinned and integrity-checked, whether a restrictive CSP is deployed, and whether rollback is available. Obtain owner evidence rather than attempting deployment changes. Server-side write permissions remain unverified. Do not attempt hosted mutations even if backups exist.

## Run

From `/opt/elite`:

```bash
python3 tools/security/integrity_review.py --original /opt/eliteapptesting/original --managed /opt/elite --output /opt/eliteapptesting/evidence/security/integrity-baseline.json
```

For subsequent checks use `--baseline /opt/eliteapptesting/evidence/security/integrity-baseline.json` and a different output filename. Keep evidence outside Git. Reports contain hashes, sizes, fixed descriptions and line numbers, not matched source text. The tool is pattern-based and does not prove absence of vulnerabilities.
