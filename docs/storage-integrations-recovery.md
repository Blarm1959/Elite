# Elite – Storage, integrations and recovery assessment

Release purpose: complete the initial offline assessment. No hosted writes, deletion, uploads, notification submissions, service disruption or restore actions. No changes to the developer's application. Source references are not confirmed vulnerabilities. Evidence stays outside GitHub.

## Storage and document security

The live adapter in `data.js` references the Supabase `photos` bucket, uploads with browser-reported content type, and requests signed URLs for 3,600 seconds. The demo adapter instead stores data URLs in browser localStorage. Uploads occur before issue/update insertion, so failed database inserts may leave orphaned objects; hosted cleanup is unknown. Document metadata and query media paths are rendered in `app.js`; permissions to retrieve metadata do not establish independent permissions to retrieve files. The local installation lacks the original drawings and videos.

| Control | Required evidence / recommendation | Status |
|---|---|---|
| STO-001 bucket access | Owner-provided storage policies and grants; deny by default | Not verified |
| STO-002 confidential drawings | Verify file hosting and access policy independently of job metadata | Not verified |
| STO-003 videos and documents | Check authorised roles, cache policy and expiry | Not verified |
| STO-004 signed URLs | Confirm object-level entitlement before issuing URLs; assess lifetime and bearer-link handling | Not verified |
| STO-005 uploads | Server-enforced size, type/content checks, quotas and safe filenames | Not verified |
| STO-006 replacement | Owner-provided policies governing object overwrite | Not verified |
| STO-007 deletion | Owner-provided deletion permissions and orphan cleanup policy | Not verified |
| STO-008 cross-client isolation | Owner-provided policies linking objects to authorised jobs | Not verified |

## External integrations

The original `app.js` loads spreadsheet data via a dynamically inserted Google script callback and caches rows locally. The owner should confirm sharing settings, data sensitivity and cache retention. The original Netlify notification code posts order form data; the managed version disables this call. The owner should review notification validation, spam controls and error monitoring; do not submit test forms. The original HTML references external JavaScript and font resources. Review dependency inventory, version pinning, content integrity and content security policy. The managed copy intentionally excludes those dependencies. The public Supabase client key is not inherently a secret; owner must verify that no privileged service key is shipped to browsers and that database permissions are independently enforced.

## Backup and recovery

The owner reports having copies of the application and database. This is not evidence of a successful restore. Request the following without production credentials or customer records:

| Control | Evidence required |
|---|---|
| REC-001 | Versioned source and deployment backup, ownership and access controls |
| REC-002 | Database backup schedule, retention, schema, roles, RLS, functions, triggers and test-data recovery |
| REC-003 | Separate file/object backup, consistency with database references |
| REC-004 | Owner-operated isolated restore drill, recovery point/time objectives, credential rotation and incident procedure |

Recovery testing must be performed by the owner or in a separately authorised disposable environment; never restore over the hosted test application. Record date, scope, evidence, result and remaining limitations. Review backups for restricted access and test restore completeness. The local static-site rollback mechanism is not a hosted database backup or recovery test.

## Run offline inventory

`python3 tools/security/storage_recovery_review.py --source /opt/eliteapptesting/original --output /opt/eliteapptesting/evidence/security/original-storage-recovery.json`

Repeat with `--source /opt/elite` and `managed-storage-recovery.json`. The tool emits marker names and line numbers only, not matching source text or credentials. It makes no network requests. Recovery statuses deliberately remain NOT VERIFIED. The marker IDs used by the tool are reference categories, not one-to-one test results in the control table. A zero match does not establish a control is safe or absent.

## Next step

Consolidate confirmed preview-link logout behaviour and source observations, separate tool tests from application security tests, and obtain owner-provided policy/backup evidence. Do not represent the initial report as a completed penetration test or a security certification.
