# ICPCMS architecture

The browser uses a same-origin reverse proxy for a React client and versioned Django REST endpoints. PostgreSQL owns transactional complaint data. Redis and Celery are intended for asynchronous processing. Evidence requires private object storage and quarantine before disclosure.

## Database relationships

A user has one or more scoped role grants. A consumer owns many complaints. A complaint belongs to a province, may be assigned to one officer, and has many workflow events. Planned related entities include evidence, party-specific communications, mediation sessions, remedy obligations and verified outcomes. Complaint state and its event must commit together.

## Initial permission matrix

| Role | Visibility | Initial actions |
|---|---|---|
| Consumer | Own complaints | Submit and track |
| Customer Service Officer | Granted province | Screen, accept or reject |
| Complaints Supervisor | Granted province | Assign eligible officers |
| Complaints Officer | Assigned complaints within granted province | Start investigation and propose resolution |
| Compliance Officer | Granted province | Verify implementation |
| Complaints Supervisor | Granted province | Approve proposal and close verified cases |
| Other roles | No case access in initial implementation | Pending dedicated policies |

## Initial transition matrix

| From | To | Authority and condition |
|---|---|---|
| Submitted | Accepted | Intake officer |
| Submitted | Rejected | Intake officer with reason |
| Accepted | Assigned | Supervisor selects an active officer scoped to province |
| Assigned | Investigating | Assigned officer |
| Investigating | Proposed | Assigned officer with proposed remedy |
| Proposed | Approved | Supervisor |
| Approved | Verified | Compliance officer with verification record |
| Verified | Closed | Supervisor with recorded outcome |

These transitions are implementation assumptions pending CPC validation. They do not establish statutory procedures.

## Implementation checklist

1. Establish database configuration, session authentication, scoped roles and audit events.
2. Deliver complaint submission, tracking and staff transitions.
3. Implement evidence, communications, account verification and MFA.
4. Implement operational and regulatory modules.
5. Implement intelligence, reporting and public services.
6. Complete security, accessibility, load, recovery and institutional acceptance checks.

## Implemented schema

~~~mermaid
erDiagram
    USER ||--o{ GRANT : holds
    USER ||--o{ COMPLAINT : submits
    USER |o--o{ COMPLAINT : assigned_to
    COMPLAINT ||--|{ WORKFLOW_EVENT : records
    USER ||--o{ WORKFLOW_EVENT : performs
    USER |o--o{ WORKFLOW_EVENT : assigned_officer
~~~

## Operating components

Nginx serves the frontend and forwards API requests. Django and PostgreSQL own the complaint lifecycle. Private object storage holds evidence while the complaint database holds the digest, uploader and scan state. Redis brokers Celery jobs. Celery Beat schedules evidence scans and processes email delivery attempts. Development can run on SQLite without Docker.

~~~mermaid
flowchart LR
    Browser --> Gateway
    Gateway --> UI[React build]
    Gateway --> API[Django REST]
    API --> DB[(PostgreSQL)]
    API --> Bucket[(Private evidence)]
    Beat --> Redis
    Redis --> Worker
    Worker --> DB
    Worker --> Bucket
    Worker --> ClamAV
    Worker --> SMTP
~~~

Complaint transitions, formal supplier disclosures, approved role grants, case reassignment and complaint notices are separate database records. A draft becomes a complaint once. The consumer remains the owner if intake creates the complaint on their behalf. A supplier receives a deliberately scoped disclosure instead of the complaint record. Provincial scope transfers and specialist assignments update the access query without rewriting prior activity.

An officer proposes financial or non-financial remedies. Supervisor approval promotes the obligations to agreed. Compliance can record partial, non-compliant or verified findings, but an outstanding obligation prevents the case verification transition. Reopening archives prior obligations so their history and verification findings can be retained.
