# Changelog

## Unreleased — 2026-12-08

- **Browser sign-in for every edition:** OIDC authorization code + PKCE with a signed `robotops_session` cookie (`/api/v1/auth/*`). Self-hosted Community works with any OIDC provider and joins `ROBOTOPS_DEFAULT_ORG_ID`; Sensifai-hosted Enterprise signs in with Sensifai (Logto). Migration `0003` adds identity and subscription tables.
- **Hosted-mode core:** `ROBOTOPS_DEPLOYMENT_MODE`, fail-fast configuration validation, subscription-to-access mapping that never gates E-Stop, cancel or reconcile, and the `POST /api/v1/marketplace/webhooks` route (returns `503` when not Sensifai-hosted).
- **Console redesign:** new landing page with product film, How it works documentation page, overview dashboard, Radix-based form controls and dialogs, light/dark themes with WCAG-checked contrast, confirmation steps for E-Stop clear and member removal.
- **Web image:** `deploy/Dockerfile.web` now ships `web/public` (logo, favicons, landing media) and accepts `NGINX_CONF`; `deploy/nginx.hosted.conf` serves the console without the demo Keycloak.

## 1.0.0-rc.1-repo-split (SensiOS Repository Architecture & Migration) — 2026-12-08

Established official dual-repository open-core layout across `Sensifai-BV/sensios` (Community Core) and `Sensifai-BV/sensios-enterprise` (Private Enterprise Extensions) preserving `1.0.0-rc.1` / `1.0.0rc1` functionality and verification evidence:

- **Repository Boundary Enforcement:** Migrated proprietary modules (`enterprise/` -> `robotops-enterprise`, `deploy/Dockerfile.enterprise`, `deploy/enterprise/` Compose/Helm, Enterprise tests) strictly into `Sensifai-BV/sensios-enterprise`.
- **Clean Community Packaging:** Updated `pyproject.toml`, regenerated `uv.lock` and `deploy/requirements.community.txt` without `robotops-enterprise`, parameterized `deploy/Dockerfile.web` `NODE_IMAGE` (`node:24-alpine` default), excluded offline GPL-linked creative scripts and internal planning archives, and kept Community Playwright + backend acceptance tests standalone.
- **Automated Boundary, Contract & Documentation CI:** Added `scripts/check_boundaries.py`, `scripts/check_docs.py`, `tests/unit/test_community_enterprise_boundary.py`, GitHub workflows (`.github/workflows/{ci,boundary-and-docs,release-dry-run}.yml`), legal matrices (`docs/legal/`), ADRs, and full `SensiOS` documentation suite.
- **Pre-Public Legal Gate Retained:** Both `Sensifai-BV/sensios` and `Sensifai-BV/sensios-enterprise` were initialized as **private** repositories until Sensifai B.V. IP counsel approves open-source licensing (`Apache-2.0`), contributor governance (`DCO` vs `CLA`), and third-party dependency notices (`psycopg` `LGPL-3.0-only`).

## 1.0.0-rc.1 (Product Acceptance Release Candidate) — 2026-12-08

Stabilized **Sensifai RobotOps — Universal Robotics Operating Platform** (`SensiOS`) into a frozen, versioned Release Candidate (`1.0.0-rc.1` SemVer / `1.0.0rc1` PEP 440) with full installation verification, backup/restore drills, container SBOMs, and 16 independent end-to-end Playwright + backend acceptance tests:

- **Version Freeze & Packaging Alignment:** Aligned Python workspace packages (`robotops-contracts`, `robotops-adapter-sdk`, `robotops-control`, `robotops-edge`, `robotops-telemetry-worker`, `robotops-sim-runner`, `robotops-enterprise`, `robotops-ros2`, `robotops-ros1-bridge`, `robotops-fleet-interop`), `web/package.json`, FastAPI app version, `uv.lock`, `deploy/requirements.community.txt`, `web/package-lock.json`, and Helm charts to `1.0.0-rc.1` / `1.0.0rc1`.
- **UI & Entitlement Acceptance Closure:** Added `GET /api/v1/orgs/{org_id}/entitlements` (quota usage vs plan caps + safety-exempt actions without `robotops_enterprise` imports), Organization/Workspace/Site/Fleet CRUD UI, mission queue refresh, explicit `Abort` + `OUTCOME_UNKNOWN` reconciliation controls, and dynamic billing/quota visibility.
- **Playwright + `axe-core` End-to-End Acceptance Suite:** Verified auth, workspace switching, CRUD, probe health, SHA-256 approvals, MCAP frame inspection, offline Edge WAL recovery, cross-org isolation, E-stop lockouts, and WCAG accessibility.
- **Operational Runbooks, Secret-Free Templates & DR Scripts:** Added `.env.example` templates and PostgreSQL 17 + SeaweedFS + spool `deploy/scripts/{backup-stack,restore-stack}.sh` with SHA-256 verification.

## 1.0.0 (V1 Release Candidate Hardening) — 2026-12-08

- **PostgreSQL 17 Persistence Across All Control Plane Paths:** Alembic migrations `0001_initial_multi_tenant_rls` and `0002_operational_persistence_tables` (`NOBYPASSRLS` + `FORCE ROW LEVEL SECURITY`), transactional `FOR UPDATE` lease fencing, `FOR UPDATE SKIP LOCKED` command queues, and fail-closed production runtime checks.
- **Hexagonal Plugin Decoupling:** Enterprise extensions loaded exclusively via `robotops.plugins` Python entry point; Community Core raises `403` / `RuntimeError` cleanly when Enterprise features are requested without an Enterprise plugin.
- **Live ROS 2, Edge Gateway WAL, E-Stop Cancellation & MCAP Pipeline:** Verified ROS 2 Lyrical/Jazzy HTTP/DDS health probes, isolated ROS 1 Noetic bridge translation, active mission cancellation on E-Stop, Edge SQLite WAL crash recovery, and CRC-verified MCAP archives.
