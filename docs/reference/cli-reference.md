# CLI Reference

## `robotops` (`robotops-control`)

Defined in [services/control_api/src/robotops/cli/main.py](../../services/control_api/src/robotops/cli/main.py):

- `robotops serve [--host 127.0.0.1] [--port 8000] [--sandbox-seed]` — Run Control Plane FastAPI/SSE ASGI server (`--sandbox-seed` is strictly rejected when `ROBOTOPS_ENVIRONMENT=production`).
- `robotops contracts-export` — Regenerate JSON Schema files (`packages/contracts/schemas/`) and `packages/contracts/ts/contracts.ts`.
- `robotops mcp [--transport stdio]` — Launch MCP STDIO server (`stdio_server.py`).
- `robotops conformance --adapter-url <URL> [--robot-id rob-1] [--capability-id nav.navigate_to_pose@1.0.0]` — Execute `run_adapter_conformance_suite()` against a live HTTP robot adapter.
- `robotops status` — Print JSON edition and environment metadata.

## `robotops-mcp-stdio`

Defined in [services/control_api/src/robotops/mcp/stdio_server.py](../../services/control_api/src/robotops/mcp/stdio_server.py):

- `robotops-mcp-stdio [--org-id org-alpha] [--read-write]` — Run governed MCP STDIO server (defaults to `read_only=True` unless `--read-write` is supplied).

## `robotops-edge` (`robotops-edge`)

Defined in [services/edge_gateway/src/robotops_edge/main.py](../../services/edge_gateway/src/robotops_edge/main.py):

- `robotops-edge [--gateway-id gw-01] [--org-id org-alpha] [--site-id site-1] [--upstream-url https://127.0.0.1:8443] [--adapter-url http://127.0.0.1:19220] [--robot-id rob-1] [--wal-path ./edge-wal.db] [--ca-cert ...] [--client-cert ...] [--client-key ...] [--interval-s 2.0] [--once]` — Start Zone 2 Edge Gateway probe and outbound pull/sync loop with SQLite WAL persistence.

## `robotops-export-contracts`

Defined in [packages/contracts/pyproject.toml](../../packages/contracts/pyproject.toml) — standalone script exporting schemas & TypeScript contracts.
