# Quickstart with Docker Compose

Run the self-hosted **SensiOS Community** stack (PostgreSQL 17 RLS + Alembic migrations + SeaweedFS S3 + Keycloak 26.8.2 OIDC + `control_api` + Nginx/React Web Console).

## Prerequisites

- Docker Engine & Docker Compose v2
- Ports `5432`, `8000`, `8080`, `8180`, `8333` available on `127.0.0.1` (override via `.env` variables)

## Steps

```bash
cd deploy/community
cp .env.example .env
# Edit .env: set strong unique values for ALL CHANGE_ME_* secrets!
docker compose --env-file .env up -d --build
```

## Verify Health & Access Console

```bash
curl -fsS http://127.0.0.1:${ROBOTOPS_API_PORT:-8000}/healthz
curl -fsS http://127.0.0.1:${ROBOTOPS_API_PORT:-8000}/readyz
```

Open `http://127.0.0.1:${ROBOTOPS_WEB_PORT:-8080}` in your browser and sign in via the configured OIDC provider (`http://127.0.0.1:${ROBOTOPS_KC_PORT:-8180}/realms/robotops`, realm definition at [deploy/keycloak-realm.json](../../deploy/keycloak-realm.json)).

For backup/restore runbooks, see [Backup & Restore](../operations/backup-and-restore.md).
