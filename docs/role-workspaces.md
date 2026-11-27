# Role workspaces

Each role signs in to its primary workspace. The sidebar shows the modules for the account's current roles, with backend permissions and provincial or object-level checks enforced independently.

| Role | Primary workspace | Other available areas |
|---|---|---|
| Consumer | My complaints | Submission, profile, notifications |
| Customer Service Officer | Complaint inbox | Assisted intake, stakeholder review, notifications |
| Complaints Officer | Assigned complaints | Case activity, remedy proposals, supplier disclosure, notifications |
| Investigation Officer | Assigned cases | Investigation activity, evidence, tasks, notifications |
| Mediation Officer | Assigned cases | Mediation, appointments, notifications |
| Complaints Supervisor | Provincial complaint inbox | Assignment, assessments, stakeholder review, task escalations, reporting, notifications |
| Provincial Manager | Provincial complaint inbox | Transfers, task escalations, recalls, reporting, notifications |
| Legal Officer | Assigned cases | Confidential legal records and notices, notifications |
| Compliance Officer | Provincial complaints | Remedy verification, recalls, notifications |
| Executive Management | Operations reports | Recall publication, notifications |
| Supplier Representative | Supplier portal | Disclosed cases, replies, settlement decisions, notifications |
| External Stakeholder | Stakeholder records | Submission and batch import, notifications |
| Auditor | Administration | Administrative audit records, notifications |
| System Administrator | Administration | Public content, verified organisations, notifications |
| Super Administrator | Administration | Accounts, audit, public content, verified organisations, notice templates, notifications |

The browser navigation test signs in with every fictional role, opens the modules listed in its sidebar and checks a direct URL that role lacks access to. Individual workflows have separate tests. See [the requirement coverage table](progress.md) for the remaining acceptance work.
