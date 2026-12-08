# Community Self-Hosting Deployment (`deploy/community/`)

SensiOS Community deploys via Docker Compose ([deploy/community/compose.yaml](../../deploy/community/compose.yaml)) using hardened non-root containers (`UID 10001` on `control_api`, read-only/Nginx SPA on `web`).

## Topology Launched by `compose.yaml`

1. `postgres` (`postgres:17-alpine`) — Primary tenant-isolated System of Record
2. `migrate` (`deploy/Dockerfile.control`) — Runs `alembic upgrade head` once and configures `robotops_app` password
3. `seaweedfs` (`chrislusf/seaweedfs:latest`) — Local S3-compatible MCAP archive store (`-s3.port=8333`)
4. `keycloak` (`quay.io/keycloak/keycloak:26.8.2`) — Local OIDC provider seeded from `deploy/keycloak-realm.json`
5. `control_api` (`deploy/Dockerfile.control`) — Runs `robotops serve --host 0.0.0.0 --port 8000` with `ROBOTOPS_EDITION=community`, `ROBOTOPS_STRICT_RUNTIME_ROLE_CHECK=true`, `ROBOTOPS_USE_IN_MEMORY_REPOS=false`
6. `web` (`deploy/Dockerfile.web`) — Builds React 19 Vite SPA and serves via Nginx with API reverse proxy (`deploy/nginx.web.conf`)

## Security Hardening Checklist Before Production Use

- Replace **every** `CHANGE_ME_*` credential in `.env`.
- Replace the bundled local Keycloak development realm (`deploy/keycloak-realm.json`) with your managed OIDC/JWKS identity provider.
- Place TLS termination (reverse proxy / ingress) cleanly in front of Nginx port `80` and API port `8000` (binds to `127.0.0.1` by default).
