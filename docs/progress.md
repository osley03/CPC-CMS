# ICPCMS requirement coverage

The local application implements the primary complaint workflow and supporting staff, public and partner workspaces. This table tracks outstanding parts of the full statement of work.

| Module | Working features | Outstanding acceptance work |
|---|---|---|
| 1. Accounts | Email verification, password recovery, staff TOTP, account provisioning, login quotas, logout | Session inventory, self-service factor recovery, mobile verification, security alerts |
| 2. Consumer | Profile, Zimbabwe phone validation, language and contact preferences, complaint ownership | Profile correction approvals, consent versions, deduplication |
| 3. Complaint submission | Server-backed wizard, resumable drafts with evidence, transaction details, consent, idempotent submission, acknowledgement | Richer taxonomy and duplicate triage |
| 4. Tracking | Status history, PDF acknowledgement, public workflow updates, case communications, review requests | Appointment calendar and all outstanding action types |
| 5. Communication | Case messages, information requests and replies, unread tracking | Message-specific attachments and external delivery history |
| 6. Satisfaction | Three ratings, comments, outcome confirmation, review and reopening requests | Moderation and detailed surveys analytics |
| 7. Education | Searchable multilingual article catalogue with draft, publish and withdraw | Approved institutional copy and reviewed translations |
| 8. Inbox | Scoped search, references, status, pagination, staff-assisted intake | Advanced filters, saved searches, bulk assignment and exports |
| 9. Assessment | Structured jurisdiction, eligibility, risk and rationale, plus scoped acceptance, documented rejection and information requests | Formal scoring and institutional assessment rules |
| 10. Case management | Assignment and reassignment, specialist routing, interprovincial transfer, reopening | Department routing, grouped investigations and automatic assignment |
| 11. Investigation | Scoped investigation plans, inspection and interview records, submitted findings and independent approval or return | Formal report exports and investigation templates |
| 12. Evidence | Secure uploads, ClamAV quarantine, private storage interface, hashes, scoped download, actor logs | Versioning, retention, archival and live ClamAV/S3 verification |
| 13. Mediation | Scoped sessions, attendance, proposals and separate consumer and supplier decisions | Signed agreements and detailed outcome reports |
| 14. Resolution | Proposed and agreed obligations, approval, partial and verified findings, consumer confirmation, final closure | Separate closure request and multi-level approval policies |
| 15. Escalation | Manual escalation, automatic overdue-task queue and provincial resolution history | Additional triggers, escalation levels and recipient rules |
| 16. Tasks | Case tasks, completion, cancellation, rescheduling history and overdue reporting | Delegation, dependencies, recurring tasks and working-day rules |
| 17. Appointments | Conflict-checked case scheduling, rescheduling, cancellation and completion | Calendar, booking approvals and attendance history |
| 18. Suppliers | Verified organisation registry with approved representatives | Branch, contact, linkage and compliance master data |
| 19. Supplier portal | Formal disclosure with deadlines, authorised replies, proposals and corrective updates | Evidence and approved invitations, business profile self-service |
| 20. Legal | Scoped legal records, referrals, versioned notice templates, approval, PDF and issuance history | Institutional template validation and external service of process |
| 21. Compliance | Structured obligations and documented partial, non-compliant and verified findings | Inspection plans, structured compliance evidence and escalation automation |
| 22. Stakeholders | Verified memberships, individual submissions, Excel and CSV preview and import, scoped review | Correction workflow and scheduled reporting |
| 23. Recall | Proposal, provincial approval, executive publication, progress and closure | Product master data, links to complaints and detailed monitoring |
| 24. Intelligence | Complaint trend and provincial totals | Related complaint detection, watchlists, incident signals and verified violation analysis |
| 25. Staff | Invitation command, roles, scoped grants, account suspension and reactivation | Employee profiles, temporary access and delegated responsibilities |
| 26. Geography | Ten provinces, district, office and department management, scoped transfers | District-level performance and routing integration |
| 27. Reporting | Scoped operational totals, satisfaction, trends, CSV/Excel/PDF exports and access history | Remaining report families and saved schedules |
| 28. Notifications | In-app notices and email delivery queue with retries, read states and user email preference | SMS and WhatsApp, delivery dashboard and template management |
| 29. AI | Approved-service integration for redacted advisory requests with supervisor review, disabled by default | Approved deployment, live model testing and remaining advice types |
| 30. Administration | Catalogue, geography, content and account management, configuration event records and database health | Institutional branding, configurable workflow engine, consolidated tamper-resistant audit and operations monitoring |

## Institutional decisions

CPC approval is needed for official branding and institutional content, case authority and transfer rules, designated admission and closure procedures, departmental routing, legal templates, data retention, privacy text and external provider processing agreements. Demonstration reference identifiers and fictional roles are configured for use in local development.

## Verification boundaries

The local tests use SQLite and fictional accounts. The production Docker configuration requires a supported host and approved SMTP, S3 and TLS settings. ClamAV quarantine behaviour is tested through the application boundary with a controlled scan result. Live ClamAV, PostgreSQL, Redis, production SMTP, TLS and disaster recovery still require integration validation.

## Local acceptance

The end-to-end HTTP exercise passed using actual sessions for the fictional consumer, intake officer, supervisor, complaints officer and compliance officer. It covered idempotent case submission, PDF acknowledgement, requests and responses, assignment, obligations, compliance checks, consumer confirmation and survey, closure, notifications and CSV, XLSX and PDF operations exports.

The latest local HTTP run also attached a fictional PDF to the draft before submission and found it on the resulting complaint in the pending scan state. The build passed TypeScript and Vite checks. Twenty backend tests and two frontend unit tests passed, and Django reported no migration drift.
A Chromium smoke test passed against the running development instance, confirming consumer sign-in and display of database-backed complaints in the workspace.
Both Chromium tests passed in the final isolated run. The full browser scenario exercised evidence staging, multi-role sign-in and sign-out, information requests, assignment, remedy approval and verification, feedback, closure and management reporting.

## Role workspace update

All 15 roles have a sidebar and a role-specific landing route. The latest backend run passed 24 tests, including 15 role-access subtests. The local HTTP acceptance run passed after source recovery. It confirmed the complaint lifecycle and all three report formats. The build and both frontend unit tests also passed. See [the role workspace matrix](role-workspaces.md) for the available navigation.
