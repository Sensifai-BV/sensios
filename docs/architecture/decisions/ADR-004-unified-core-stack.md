# ADR-004: Unified Core Stack (Python 3.13, PostgreSQL 17, React 19 + Vite 6)

- **Status:** `VERIFIED` / Active Baseline (`1.0.0-rc.1`)
- **Context:** Multi-language sprawl (`Go + Rust + C++ + Python` + simultaneous Kafka, NATS, ClickHouse, and OpenSearch clusters) adds disproportionate operational burden for initial self-hosted Community and site deployments.
- **Decision:** Standardize Control API (`FastAPI`), Zone 2 Edge (`robotops-edge`), Telemetry/Sim (`mcap`, `.safetensors`), and MCP (`mcp==2.3.0`) on Python 3.13/3.14; standardize persistent state and RLS multi-tenancy on PostgreSQL 17; use SQLite WAL on Edge and SeaweedFS / POSIX S3 for binary MCAP archives; and use React 19 + Vite 6 + Tailwind v4 SPA (`web/`) for the browser UI. Defer NATS/Temporal/ClickHouse to explicit scale milestones.
- **Consequences:** Reproducible `docker compose` stack, strict `mypy --strict` coverage across 79 Community files, unified schema validation without cross-language translation drift.
