# Control Plane & Zone 2 Edge Runtime

## Control Plane Internals (`services/control_api`)

- **Application Container:** `ControlPlaneContainer` wires `OIDCJWKSVerifier`, `PgTenantOrgRepository` (or explicit dev `InMemoryTenantOrgRepository`), `PgAuditChainRepository`, `PgRobotRegistryStore`, `PgMissionOpsStore`, `PgEnterpriseOpsStore`, `PolicyDecisionEngine`, `MissionEngine`, and `OrgIsolatedObjectArchive`.
- **PostgreSQL 17 Fail-Closed Persistence:** Migrations (`0001_initial_multi_tenant_rls`, `0002_operational_persistence_tables`) configure role `robotops_app` (`NOSUPERUSER NOBYPASSRLS`) and `FORCE ROW LEVEL SECURITY` using `app.current_org_id` transaction settings. Startup executes `assert_runtime_role_not_bypass_rls()` when `strict_runtime_role_check=true`.
- **SSE Event Streaming:** Per-organization channel isolation uses `namespaced_sse_channel(org_id, "control")` at `GET /api/v1/orgs/{org_id}/events/stream`.

## Zone 2 Edge Gateway (`services/edge_gateway`)

- **`EdgeWALStore`:** SQLite database initialized with `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = FULL`, and `busy_timeout = 5000`. Maintains `outbox_events`, `robot_leases`, `edge_executions`, and `fault_records`.
- **Idempotency & Crash Recovery:** `execute_local_step()` checks `get_execution(step_correlation_id)` first; `claim_or_advance_lease()` rejects stale/replayed commands raising `StaleFencingTokenError`. After SIGKILL/restart during an offline partition, pending `outbox_events` flush cleanly to Control API `/api/v1/edge/sync` deduplicated by `idempotency_key`.
- **mTLS (`mtls.py`):** `build_mtls_client_ssl_context()` and `build_mtls_server_ssl_context()` enforce `ssl.TLSVersion.TLSv1_3` and `ssl.CERT_REQUIRED`, parsing `spiffe://` URIs from SubjectAlternativeName extensions (`extract_spiffe_san_uris`).
