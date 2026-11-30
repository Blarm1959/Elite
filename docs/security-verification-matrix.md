# Outstanding verification matrix

All entries below are NOT VERIFIED unless explicitly noted. Expected permissions need owner confirmation. A denial in one scenario does not establish universal protection.

| Area | Expected control | Evidence required |
|---|---|---|
| Anonymous access | Protected data denied by default | Owner-approved read-only fixture evidence and anonymous grants/policies |
| Authentication | Protected requests require verified identity | Auth configuration and bounded read-only verification |
| Logout | No unintended reauthentication | BUG-001 previously observed; retest after owner correction |
| Client isolation | Own authorised jobs only | Two distinct synthetic client fixtures; owner-approved expected results |
| Employee isolation | Only authorised colleague data | Role matrix and separate synthetic employee fixtures |
| Financial access | Restricted by role and client scope | Grants, row/field controls and permitted read evidence |
| CRUD | Per-operation, row and field controls | Policy definitions; write/delete behaviour requires isolated replica or owner-provided tests |
| RPC and views | Equivalent access controls | Function/view definitions, execution grants and security context |
| Reports/exports | Same restrictions as underlying data | Report definitions and authorised fixture results |
| Job access and roles | Only authorised administrators manage grants | Policy definitions and owner review |
| Documents/photos | File access matches job permission | Storage and document hosting configuration, authorised synthetic file checks |
| Branding/deployment | Only deployment principals can change files | Netlify/Git permissions and deployment logs; no hosted modifications |
| Content rendering | Untrusted content safely rendered | Offline code review and isolated synthetic rendering tests |
| Integrations | Restricted sharing and notification use | Owner configuration review; no notification submissions |
| Recovery | Restorable database, files and configuration | Owner restore evidence from separate test environment |

## Running consolidation on LXC 142

From `/opt/elite`, run `python3 tools/security/consolidated_report.py --evidence /opt/eliteapptesting/evidence/security --output /opt/eliteapptesting/evidence/security/consolidated-assessment.json`. All eleven input reports from v1.0.4–v1.0.9 must exist. Missing/invalid inputs fail closed. Output contains counts only and is stored with private permissions. Do not commit evidence to GitHub. This is an offline summary, not new verification.
