# Development acceptance walkthrough

Start the application and seed fictional records using the README. Use separate sessions or sign out before switching roles.

1. As consumer, complete the complaint wizard, attach fictional supporting evidence, submit it, save the reference and download the acknowledgement. The record will show its quarantine state until a configured scanner returns a verdict.
2. As intake, open the record by reference and request clarification. As consumer, open the request, mark it read and submit a reply.
3. As intake, accept the complaint. As supervisor, assign it to the complaints officer.
4. As officer, start the investigation, record activity and create a proposed remedy obligation. Record a manual supplier reply or disclose an approved summary to a verified supplier.
5. As supervisor, approve the proposal. As compliance officer, record the result for each agreed obligation, then verify the complaint. An outstanding or partial obligation prevents verification.
6. As consumer, confirm receipt of the remedy and complete the satisfaction survey. As supervisor, close the case and check the operations report and its downloads.
7. As consumer, request reopening. As supervisor, record the reason for reopening. Confirm that the original history is retained.
8. Compare access from a different consumer or an unauthorised supplier. Verify that the original private record is unavailable.

Run the browser suite with npm run test:e2e from frontend. For a running fictional-data instance, run .venv/Scripts/python.exe scripts/check-local.py from the repository root to exercise the workflow through the frontend gateway. That command creates and closes a fictional complaint and checks its notice, acknowledgement and report downloads.

A full institutional acceptance test additionally needs approved policies and content, environmental credentials, real integration tests, accessibility review and disaster-recovery testing.
