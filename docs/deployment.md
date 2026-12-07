# Deployment and operations

## Environments

Use the local launcher for development and the development Docker Compose stack for an integration environment with fictional data. Use a separate database, storage bucket, hostname, mail identity and credentials for staging and production. Run the same release image and acceptance checks in staging before institutional deployment.

The production Compose file exposes ports 80 and 443 on the deployment host. On approved infrastructure, provide DNS, trusted TLS certificate and key files, a private S3-compatible bucket with access logging and encryption, an SMTP account and separate strong Django and TOTP encryption secrets. Configure the deployment firewall and restrict administrative shell access. Provide secrets through the approved runtime secrets mechanism and keep them out of source control and command history.

Set ICPCMS_HOST, ICPCMS_TLS_DIR, DJANGO_SECRET_KEY, ICPCMS_TOTP_KEY, POSTGRES_PASSWORD, ICPCMS_SMTP_HOST, ICPCMS_SMTP_USER, ICPCMS_SMTP_PASSWORD, ICPCMS_FROM_EMAIL and ICPCMS_EVIDENCE_BUCKET. The TLS directory must contain fullchain.pem and privkey.pem. Set ICPCMS_EVIDENCE_ENDPOINT and AWS_REGION when required. Supply credentials through an approved workload identity or scoped S3 credentials. Verify that AES256 server-side encryption is supported by the configured storage provider.

```sh
docker compose -f docker-compose.production.yml config --quiet
docker compose -f docker-compose.production.yml up --build -d
```

Issue staff or external representative roles from an authorised administrative shell. Example command with a fictitious address:

```sh
docker compose -f docker-compose.production.yml exec backend python manage.py provision_staff officer@example.invalid officer --province harare
```

The command emails an initial password link and prints an authenticator URI. Give the URI only to the intended user through an approved private channel. Store the TOTP encryption key separately from the database backup. External representatives additionally require a verified organisation and approved membership in the administration workspace. Production startup must never load demonstration accounts.

## Monitoring and recovery

Check /health/ for database reachability. Monitor the gateway, PostgreSQL, task workers, Redis, ClamAV definition currency, evidence backlog and email retries using the infrastructure monitoring service. Schedule an encrypted PostgreSQL export with scripts/backup-postgres.sh using an approved age recipient and protected destination. Back up private evidence separately under the institutional retention plan. Test restores into an isolated database and bucket to validate that both the metadata and evidence checksums match. Do not restore over a live database during testing.

To investigate an evidence backlog, run python manage.py scan_evidence --limit 25 inside the backend container after checking ClamAV availability. A document remains unavailable until a successful scan. Any damaged object fails integrity validation and is quarantined.

PostgreSQL deployment, complete restoration, live SMTP delivery, S3 and ClamAV end-to-end validation require access to approved infrastructure or a Docker host.

Celery Beat checks for overdue tasks every five minutes. Set ICPCMS_ESCALATION_GRACE_HOURS to the approved delay after a task's due time. The development default is 24 hours. Review the setting before production deployment.
You can invoke the same overdue-task scan on demand with python manage.py scan_overdue_tasks. It records at most one escalation per eligible task.

The Vercel backend build applies Django migrations only for production deployments; preview builds skip database changes. Enable Vercel system environment variables so the build can distinguish production from preview. Keep production database credentials scoped to the production environment.
