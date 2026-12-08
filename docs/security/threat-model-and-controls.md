# Threat Model & Security Controls

SensiOS separates **Platform Cybersecurity** and **Operational Policy Governance** cleanly from **External Zone 3 Functional Safety**.

## Implemented Security Controls Verified in Test Suites

| Threat / Attack Surface | Control in SensiOS | Test Proof |
|---|---|---|
| **Cross-Tenant IDOR / Data Leak** | `assert_api_org_match()` rejects cross-org paths (`403`); PostgreSQL 17 `FORCE ROW LEVEL SECURITY` (`app.current_org_id`) fail-closed returns `0` rows without org context | `test_pg17_rls_and_keycloak.py`, `test_iam_rbac_isolation.py`, `AC-10` |
| **PostgreSQL Superuser Bypass** | Startup enforces `assert_runtime_role_not_bypass_rls()` ensuring runtime `robotops_app` holds `NOSUPERUSER NOBYPASSRLS` | `test_pg17_rls_and_keycloak.py`, `test_release_candidate_hardening.py` |
| **Compromised / Over-Scoped AI Agents** | `AgentIdentity` intersection checks, `read-only` default in MCP Gateway, SHA-256 approval digests before actuation, prompt-injection sanitization in `guardrails.py`, instant agent revocation (`REVOKED`) | `test_mcp_gateway_http_and_stdio.py`, `AC-10` |
| **Unsafe Model Weights (`.pt` Pickle RCE)** | `validate_safetensors_artifact()` rejects non-`.safetensors` extensions AND inspects binary headers to block renamed PyTorch ZIP (`PK\x03\x04`) and Python pickle (`0x80`) files | `test_telemetry_fleet_sim.py`, `AC-15` |
| **Duplicate Physical Commands on Timeout** | `Idempotency-Key`, monotonic `fencing_token`, SQLite WAL outbox dedupe, `OUTCOME_UNKNOWN` lock forbidding auto-retry | `test_policy_mission_control_api.py`, `test_edge_wal_sigkill_and_mtls.py` |
| **Stale / Invalid Sensor Telemetry** | `EnvelopeSafetyGuard` and `PolicyDecisionEngine` reject `NaN`/`Inf` floats (`validate_finite_float`), stale timestamps (`freshness_ms > max_stale_ms`), or missing health pings | `test_adapter_sdk_and_translator.py` |
| **Insecure Dev Tokens in Production** | `use_in_memory_repos=True`, `allow_insecure_local_dev_tokens=True`, or `--sandbox-seed` raise `RuntimeError` / `SystemExit` when `ROBOTOPS_ENVIRONMENT=production` | `test_release_candidate_hardening.py` |
| **Cross-Tenant S3 Artifact Traversal** | `build_org_object_key()` & `assert_key_belongs_to_org()` block `..` traversal and enforce `orgs/{org_id}/...` prefix under SeaweedFS/POSIX store | `test_telemetry_fleet_sim.py` |
| **Tampered Audit History** | SHA-256 hash-chained `PolicyDecisionLog` records verified end-to-end via `/api/v1/orgs/{org_id}/audit/verify` and PG `audit_repo.verify_org_chain()` | `test_release_candidate_hardening.py`, `AC-12` |
