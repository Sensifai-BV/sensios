# Multi-Tenant Isolation Model

Multi-tenant isolation is enforced server-side across every implemented data plane layer (`Sensifai-BV/sensios` never relies on UI-only filtering):

1. **REST API Layer ([isolation.py](../../services/control_api/src/robotops/iam/isolation.py)):** Every `/api/v1/orgs/{org_id}/...` route validates `assert_api_org_match(principal.org_id, org_id)` and workspace/site agent bindings before querying storage.
2. **PostgreSQL 17 Storage (`0001` & `0002` Migrations):** Tables carry `org_id` columns protected by `FORCE ROW LEVEL SECURITY` bound to transaction variable `app.current_org_id`. Queries outside a tenant transaction under runtime role `robotops_app` return zero rows.
3. **Object Storage ([s3_archive.py](../../services/telemetry_worker/src/robotops_telemetry/s3_archive.py)):** MCAP recordings live under validated keys `orgs/{org_id}/sites/{site_id}/robots/{robot_id}/{filename}`. Cross-org reads fail deterministically with `PermissionError`.
4. **SSE Event Streams:** `namespaced_sse_channel(org_id, "control")` partitions live event queues strictly by `org_id`.
5. **Edge Gateway mTLS SANs:** `verify_spiffe_mtls_org()` checks `spiffe://.../{org_id}/{site_id}/{gateway_id}` against incoming telemetry/sync requests.
6. **Edge Gateway Local Envelope:** `EdgeGatewayAgent.execute_local_step()` verifies `env.org_id == self.org_id and env.site_id == self.site_id` locally before invoking hardware adapters.
