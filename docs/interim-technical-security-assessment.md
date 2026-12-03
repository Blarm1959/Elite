# Elite Workshop & Client Application
## Interim Technical, Security and Architecture Assessment

**Date:** 3 December 2026  
**Prepared by:** Bill Larman  
**Status:** Preliminary assessment — further controlled security testing required

## 1. Executive summary

Following our discussions regarding the Elite Workshop and Client application, I have undertaken an initial investigation into its technical architecture, source code, database structure, authentication mechanisms and security implementation.

Whilst the application provides considerable useful business functionality, the investigation has identified significant concerns relating to security, data confidentiality, reliability, maintainability and business continuity.

Some concerns are confirmed through examination of source code and database configuration; others require further controlled penetration testing.

My principal concern is that the application is becoming increasingly dependent on a collection of external services and architectural decisions that may become considerably more difficult and expensive to change as development progresses.

I recommend reviewing the underlying architecture before undertaking substantial further functional development. It is much easier to address these issues now than when the application has become essential to daily business operations.

## 2. Scope of investigation

The investigation has included deployed source code, PostgreSQL structure, database security policies and permissions, original migration scripts, authentication and session management, client and employee access restrictions, external dependencies, document and photograph storage, materials ordering and preliminary application testing.

No changes have been made to the hosted application or database as part of this investigation. Runtime verification of the outstanding findings will be conducted in an independent local environment.

## 3. Current application architecture

| Component | Responsibility |
|---|---|
| Netlify | Website and application hosting |
| Netlify Forms | Materials order notification submissions |
| Supabase Auth | User authentication and account management |
| Supabase PostgREST | Automatically generated database API |
| PostgreSQL | Business information and application security policies |
| Supabase Storage | Photograph storage |
| Google Sheets | Job-specific materials requirements |
| Google Fonts | Application appearance |
| jsDelivr | Delivery of Supabase JavaScript library |
| Browser localStorage | Saved login information, demonstration data and cached materials information |
| Static website files | Technical drawings, photographs and videos |

The reviewed application does not appear to have an independent application-specific server-side backend. JavaScript running in the user's browser communicates directly with Supabase and other external services. Netlify delivers the application; it does not itself authenticate Elite users or establish the application's database connection.

Supabase Auth user records reside in the PostgreSQL `auth` schema. Elite's application roles reside in `public.profiles`, and job assignments and financial access are held in `public.job_access`. The browser uses a public API key and, after login, a personal access token. The database's internal connection credentials are not supplied to the browser.

This is a recognised architecture, but it places particular importance on correct database and storage permissions.

## 4. Significant security findings

### 4.1 Login credentials embedded in website links

**Priority: High — confirmed.**

Personal application links contain reusable email and password credentials in URL parameters, rather than temporary single-use authentication tokens.

The application deliberately retains these credentials in the address bar, browser localStorage, generated application manifest and intended home-screen shortcuts. Credentials may also be retained in browser histories and hosting logs.

Anyone obtaining such a link could potentially use the associated account while the credentials remain valid.

**Recommendation:** Stop issuing password-based links. Replace them with conventional login or secure, time-limited, single-use authentication links. Assess exposure of existing credentials and arrange controlled rotation and session revocation where appropriate.

### 4.2 Signing out can automatically sign the user back in

**Priority: High — confirmed.**

The sign-out process does not remove saved personal login credentials. Restarting the application can automatically authenticate the user again using the URL or saved link. This behaviour has been observed and is supported by source code.

**Recommendation:** Ensure logout terminates the session and removes locally retained credentials that could recreate it.

### 4.3 Excessively broad database permissions

**Priority: High — configuration confirmed; runtime testing outstanding.**

All 15 application tables have broad permissions granted to anonymous and authenticated database roles, with normal CRUD access primarily restricted by PostgreSQL Row Level Security (RLS).

RLS does not automatically restrict individual columns. For example, the policy named `staff update stage` allows staff to update item rows without limiting the update to the stage field. The table includes commercially sensitive costing information. No explicit column-level grants were identified.

Other potential concerns include order approval fields, order lines, task records and supplied employee identities.

Broad grants alone do not establish anonymous access or successful exploitation. RLS and other controls must be evaluated together.

**Recommendation:** Define an explicit permissions matrix covering operations, records and fields. Consider replacing general-purpose browser-accessible CRUD with specific business operations, and remove unnecessary privileges.

### 4.4 Client photograph access

**Priority: High — policy weakness identified; runtime testing outstanding.**

The private photographs bucket permits authenticated non-pending users to read photographs without explicitly checking that the photograph belongs to an authorised job.

**Recommendation:** Enforce job-specific authorisation for photograph and document requests, including signed URL creation.

### 4.5 Commercial information embedded in JavaScript

**Priority: High if genuine — presence confirmed.**

The built-in demo database contains apparent business information: customer and project names, employee names, financial amounts, costing, technical manufacturing details, leave arrangements, project schedules and supplier information.

The JavaScript is delivered before login. Database security cannot protect embedded source data.

**Recommendation:** Remove genuine personal and commercial information from publicly downloadable code. Use entirely fictitious demo data and a separate demonstration environment.

### 4.6 Technical drawings and videos

**Priority: Potentially high — further verification required.**

Database and JavaScript references identify relative paths for drawings, photographs and videos. These appear to be static website assets. Database access restrictions do not necessarily protect the underlying files.

**Recommendation:** Ensure confidential files cannot be downloaded simply by knowing their address. Verify actual hosting access controls.

### 4.7 Materials order notifications

**Priority: Potentially high — further verification required.**

Orders are separately submitted to Netlify Forms for email notification. The reviewed browser request does not explicitly supply a Supabase authentication token or a verified database order identifier. Actual Netlify form protections remain unverified.

**Recommendation:** Generate notifications through a trusted server-side process after an authorised order has been recorded.

### 4.8 Administrator authentication

**Priority: Medium–High — configuration confirmed.**

None of the 16 authentication accounts has an enrolled MFA factor, including both administrators and accounts staff. Public registration is enabled, with new profiles normally defaulting to pending. Email confirmation is enabled.

Sessions have no configured maximum lifetime or inactivity timeout. Access tokens last one hour, but refresh tokens can extend sessions. The configured authentication site URL is localhost, which may affect recovery redirects.

**Recommendation:** Require MFA for privileged users, consider administrator-controlled invitations, review session controls and correct authentication redirect configuration. Verify email-based account linking and recovery behaviour.

## 5. Application API and authorisation

A principal architectural concern is exposing generic database operations directly to browser JavaScript, for example:

```javascript
supabase.from('jobs').select('*')
supabase.from('items').update({ stage: 4 }).eq('id', itemId)
```

The database must independently determine which rows and fields are accessible. Hiding controls in JavaScript is not a security boundary.

An alternative is to define business operations such as GetMyJobs, GetMyDocuments, GetMyPayments, GetMyTasks, ChangeItemStage, RecordMyHours, RaisePurchaseOrder, ApprovePurchaseOrder and AnswerClientQuestion.

Each operation should validate the authentication token, establish trusted identity and current permissions, authorise the operation, verify access to the target record, validate parameters and execute only the intended database operation.

For example, GetMyJobs should derive the user identity from the validated session, not a client-supplied identity parameter. A change-stage operation should update only the production stage, not arbitrary fields. Where a user may be assigned multiple jobs, current job assignments should be checked server-side. Role or access changes must not be undermined by stale token claims.

RLS remains available as defence in depth, but operation-specific APIs can simplify the security model. The existing `answer_query` and `my_payments` functions already demonstrate aspects of this approach. The browser-side `DB` abstraction may help preserve the current UI while changing the backend.

## 6. Data integrity and reliability

### 6.1 Database transactions

Purchase orders and their lines are created through separate database requests. A failure in the second request can leave an incomplete order.

**Recommendation:** Use a single transaction for related writes.

### 6.2 Notification failures

The Netlify notification request ignores network errors and does not check the HTTP result. The user may see a success message even if notification fails.

**Recommendation:** Implement reliable notification processing, error reporting, retry handling and an audit trail.

### 6.3 User identity and accountability

The order approval operation accepts the approving user's identity from browser JavaScript. The reviewed policy does not independently tie that field to the requesting user.

**Recommendation:** Derive acting-user identities and audit timestamps from trusted server-side information. Record significant operations in an appropriate audit trail.

## 7. Google Sheets dependency

A Google spreadsheet holds job-specific materials requirements. Source comments indicate Claude maintains this from quotations. The browser retrieves the sheet directly and caches its contents locally.

The actual sharing configuration remains unverified. PostgreSQL policies do not protect this external data source. The spreadsheet introduces another backup, availability and access-control dependency.

PostgreSQL already contains jobs, items, materials, orders and order lines. Consider a relational job-materials table to consolidate business records, access controls, reporting and recovery.

## 8. Platform dependency and vendor lock-in

Elite relies on Supabase as a software platform, not simply as a PostgreSQL hosting service. Dependencies include authentication, session management, generated database APIs, identity propagation and storage.

Supabase can be self-hosted, so the business is not necessarily locked into the commercial hosting provider. However, migration to conventional PostgreSQL and an independent API would require replacing several services and adapting identity-dependent security rules.

This is an operational and commercial risk, not inherently a security vulnerability. As development continues, the cost of changing methodology may increase.

## 9. Alternative architectural approach

Before substantial further development, consider an architecture comprising:

- Web application: presentation and user input.
- Independent application API: business operations, authorisation, validation, transactions and auditing.
- Authentication service: established, replaceable identity and token management, including MFA.
- Relational database: business data, application roles, permissions and integrity.
- Protected document storage: controlled delivery of confidential photographs, drawings and videos.

The API should derive identity from a validated session and authorise each business operation. The database need not expose unrestricted CRUD to browser code.

This approach would allow individual components to be replaced with less disruption and provide a clear server-side security boundary.

It is not necessary to discard the existing application. The UI, PostgreSQL schema, business rules and existing data abstraction may be reusable. Review whether an incremental migration or targeted Supabase-based improvements provide the best balance of cost, security and maintainability.

## 10. Backup and business continuity

A recovery strategy should cover complete application source, database structure and records, authentication accounts and configuration, roles and permissions, migration scripts, photographs, drawings, videos, Google spreadsheet data, hosting and deployment configuration, and securely retained administrative credentials.

Backups should be independently accessible to the business, protected from unauthorised access and supported by a documented and tested restoration procedure.

The investigation has retrieved the original ten database migrations and extensive schema metadata, but not a complete hosted database backup. Independent full restoration has not yet been demonstrated.

## 11. AI-assisted software development

There is no objection to using Claude or other AI tools to assist development. There is, however, a distinction between generating an application that appears to work and building a secure, maintainable, recoverable production system.

AI-assisted development should operate within an agreed architectural framework, including requirements for security, authentication and authorisation, data ownership, data integrity, error handling, logging, backups, testing, documentation and portability.

AI should assist with implementation of that architecture rather than determine it incrementally without independent review. The precise development process has not been established and the findings concern the resulting implementation, not the choice of AI tool.

## 12. Recommended immediate action plan

| Priority | Action |
|---|---|
| Immediate | Stop distributing reusable passwords in links; assess existing exposure |
| Immediate | Correct sign-out and automatic reauthentication |
| Immediate | Review and remove confidential data embedded in JavaScript |
| Immediate | Review client access to photographs, drawings and videos |
| Immediate | Secure privileged administrator accounts |
| Short term | Define the operation-to-role permissions matrix |
| Short term | Review record and field permissions |
| Short term | Establish reliable order transactions and notifications |
| Short term | Verify spreadsheet sharing and consolidate data where practical |
| Short term | Establish independent backups and tested restoration |
| Before major further development | Review architecture and platform dependencies |
| Before unrestricted production use | Complete independent penetration testing and verify corrective measures |

Limit substantial new functionality until the critical architectural and security questions have been resolved. Necessary corrective development should continue. If genuine sensitive information is already being handled, assess immediate exposure and appropriate containment.

## 13. Further independent testing

The planned independent local installation will permit controlled testing without interfering with the hosted system. Tests will cover unauthorised database access, cross-client isolation, employee restrictions, financial operations, protected fields, sessions, file access, audit integrity and backup/restore.

Use synthetic accounts, records and files. Keep the local replica isolated from the original Supabase project, Google spreadsheet and Netlify notification service. Preserve original security behaviour for baseline testing and distinguish any later corrective changes.

## 14. Conclusion

Elite has achieved considerable useful functionality. Positive aspects include database integrity constraints, centrally stored application roles, server-side policies, restricted functions and organised database migration history.

However, the concerns identified warrant an immediate review. I would not recommend unrestricted production use with confidential customer and financial information until the significant findings have been addressed and independently verified.

My intention is to protect the business and avoid unnecessary redevelopment. I am not recommending abandoning the existing work; I recommend establishing a clearly defined and independently reviewed architecture now, while alternative approaches remain practical.

**Bill Larman**

---

*Interim assessment based on source code, database definitions, configuration information and preliminary testing available on 3 December 2026. This is not a completed penetration test or security certification. Potential vulnerabilities are distinguished from confirmed findings. No credentials, live connection keys, or customer-specific financial amounts are reproduced.*
