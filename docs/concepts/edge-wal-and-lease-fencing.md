# Edge SQLite WAL, SPIFFE mTLS & Lease Fencing

The Zone 2 Edge Gateway ([services/edge_gateway/src/robotops_edge/](../../services/edge_gateway/src/robotops_edge/)) keeps physical site execution resilient across unreliable WAN connections without opening inbound firewall ports.

## Crash-Safe Local Storage (`EdgeWALStore`)

- Opens local SQLite with `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = FULL`, and `PRAGMA busy_timeout = 5000`.
- Persists four tables locally: `outbox_events` (keyed uniquely by `idempotency_key`), `robot_leases`, `edge_executions` (keyed by `step_correlation_id`), and `fault_records`.
- Tested in [tests/integration/test_edge_wal_sigkill_and_mtls.py](../../tests/integration/test_edge_wal_sigkill_and_mtls.py): handles mid-execution WAN dropout, SIGKILL restart without duplicating already-recorded steps, and idempotent outbox drain via `POST /api/v1/edge/sync`.

## Monotonic Lease `fencing_token`

`claim_or_advance_lease()` requires every dispatched command for a robot to carry a monotonic `fencing_token` strictly newer than obsolete sessions, raising `StaleFencingTokenError` against delayed or replayed dispatches.

## Outbound-Only TLS 1.3 SPIFFE SAN mTLS (`mtls.py`)

- `build_mtls_client_ssl_context()` / `build_mtls_server_ssl_context()` enforce `TLSVersion.TLSv1_3` + mutual certificate verification (`CERT_REQUIRED`).
- `extract_spiffe_san_uris()` validates X.509 `SubjectAlternativeName` URI strings (`spiffe://.../{org_id}/{site_id}/{gateway_id}`) matched server-side by `verify_spiffe_mtls_org()`.
