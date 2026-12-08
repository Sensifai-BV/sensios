# Observability & Audit Hash-Chain Verification

## Health & Readiness Endpoints

- `GET /healthz`: Liveness probe returning JSON `{"status": "ok"}`.
- `GET /readyz`: Readiness probe confirming PostgreSQL connectivity and active persistence configuration (`"persistence": "postgresql"` or `"memory"` in non-production sandbox).
- `GET /api/v1/orgs/{org_id}/diagnostics`: Summarizes adapter readiness metrics, `freshness_ms`, domain ID safety flags, and optional `ros2_medkit` / `foxglove_bridge` endpoint manifests.

## Cryptographic Audit Hash-Chaining

Policy evaluations (`PolicyDecisionLog`), mission transitions, and emergency stops write SHA-256 chained audit records anchored to the prior organization digest (`prev_audit_sha256`).

Operators and auditors can verify chain continuity at any time via UI (**Audit Hash Chain** -> **Verify SHA-256 Hash Chain**) or REST (`GET /api/v1/orgs/{org_id}/audit/verify`) and MCP tool `inspect_audit_chain`. Note: Structured logging uses `structlog`; OpenTelemetry traces export OTel API spans when collector exporters are attached (`opentelemetry-api` dependency).
