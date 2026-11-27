# ICPCMS

Standalone React and Django complaint management application proposed by Mornipac Consultants. This repository has a local development environment with fictional data and deployment configuration for institutional testing.

## Start locally

With dependencies installed, run from the repository root.

```powershell
node scripts/start-dev.mjs
```

Open http://127.0.0.1:5173. The launcher applies migrations and loads fictional records. Keep the terminal open while using the application. Press Ctrl+C to stop both services.

For a fresh checkout, use Python 3.12 or 3.13 and Node 24.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock
npm --prefix frontend ci
node scripts/start-dev.mjs
```

Fictional account examples include consumer@demo.example, intake@demo.example, supervisor@demo.example, officer@demo.example, compliance@demo.example, supplier@demo.example and super_admin@demo.example. Their password is `Fictional-ICPCMS-2026!`. Seeded staff are scoped to Harare where their role requires a province. Email verification links for self-registered development consumers are printed in the backend terminal by Django's console email backend. The role provisioner and authenticator enrollment are described in [deployment](docs/deployment.md).

## PostgreSQL and workers

Copy .env.example to .env and set POSTGRES_PASSWORD. The Docker development stack starts PostgreSQL, Redis, Celery worker and Beat, ClamAV, Gunicorn and Nginx.

```sh
docker compose up --build -d
docker compose exec backend python manage.py seed_demo
```

Open http://localhost:8080. Evidence remains quarantined until ClamAV has downloaded its definitions and a successful scan has run. This stack binds its web gateway to loopback.

## Verification

With DJANGO_DEBUG=1, run the following from backend with the project virtual environment active.

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pytest
```

From frontend, run `npm run build` and `npm run test:e2e`. Install Chromium with `npx playwright install chromium` or set ICPCMS_BROWSER_PATH to an installed Chromium executable. The tests start their own servers with fictional data, so stop the development launcher first.

The database health endpoint is /health/. The versioned REST API is under /api/v1/. The schema is available at /api/v1/schema/.

[Acceptance walkthrough](docs/acceptance.md) · [Architecture](docs/architecture.md) · [Deployment](docs/deployment.md) · [User guide](docs/user-guide.md) · [Requirement coverage](docs/progress.md)
