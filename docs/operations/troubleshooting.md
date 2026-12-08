# Troubleshooting Guide

## Common Failures & Root-Cause Checks

- **Startup fails with `ROBOTOPS_EDITION=enterprise requires an installed 'enterprise' edition plugin`:** You set `ROBOTOPS_EDITION=enterprise` in a Community-only installation. Keep `ROBOTOPS_EDITION=community` or deploy `Sensifai-BV/sensios-enterprise`.
- **Startup fails with `forbidden in production`:** `ROBOTOPS_ENVIRONMENT=production` detected `ROBOTOPS_USE_IN_MEMORY_REPOS=true`, `ROBOTOPS_ALLOW_INSECURE_LOCAL_DEV_TOKENS=true`, or `--sandbox-seed`. Configure real PostgreSQL (`ROBOTOPS_DATABASE_URL`) and external OIDC JWKS.
- **`assert_runtime_role_not_bypass_rls` failure on `/readyz`:** `ROBOTOPS_DATABASE_URL` connected as `postgres` superuser or a role holding `BYPASSRLS`. Switch `ROBOTOPS_DATABASE_URL` to non-privileged `robotops_app` (`NOSUPERUSER NOBYPASSRLS`).
- **Capability displays `UNAVAILABLE` despite robot topic appearing:** `compute_truthful_capability_status()` failed because `active_health_ping_ok=False` or `freshness_ms > max_stale_ms`. Verify `/robotops/health_ping` Trigger service is advertising in ROS 2/1 and clock sync (`/clock` vs wall time) is fresh.
- **Mission stuck in `RECONCILIATION_REQUIRED`:** Non-idempotent step timed out or lost ACK. Auto-retry is intentionally locked (`409`). Inspect live robot pose/state and issue explicit `POST /api/v1/orgs/{org_id}/missions/{mission_id}/reconcile`.
- **Playwright or adapter HTTP probe fails behind corporate proxy:** Ensure `NO_PROXY=127.0.0.1,localhost` (`no_proxy=127.0.0.1,localhost`) is exported; SDK `HttpAdapterClient` sets `trust_env=False` for localhost/adapter traffic.
- **`uv sync` hardlink warning on `/tmp` (`tmpfs`):** Expected across different mountpoints (`UV_LINK_MODE=copy` suppresses safely without affecting test runs).
