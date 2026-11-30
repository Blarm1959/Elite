# Offline security inventory runbook

Run from LXC 142 after publishing v1.0.4. The tool reads local source only, uses Python standard library, performs no network calls and never prints source lines or configuration values. It emits filenames, hashes, literal resource names, method categories and line numbers. The regex inventory is a starting point, not a vulnerability detector or full JavaScript parser.

```bash
cd /opt/elite && python3 tools/security/source_inventory.py --source /opt/eliteapptesting/original --output /opt/eliteapptesting/evidence/security/original-inventory.json && python3 tools/security/source_inventory.py --source /opt/elite --output /opt/eliteapptesting/evidence/security/managed-inventory.json
```

Run separately from deployment. Compare original and managed snapshots; local isolation changes must not be mistaken for original hosted security. Reports are private by default (directory 0700 and file 0600 on Linux). Only sanitised inventory summaries should be shared. No data records, URLs, credentials or source excerpts are exported. Review findings manually, confirm owner-approved roles/fixtures and acquire actual backend schema/policy definitions. Next phase is bounded read-only anonymous/authentication review after scope confirmation. Never submit hosted writes; this includes mutation RPCs and uploads.

Tests: `python3 -m unittest discover -s tests/security -p 'test_*.py'` from master repository. Documentation and scanner are excluded from Elite-App by PSTP default folders. No changes to application or release metadata.
