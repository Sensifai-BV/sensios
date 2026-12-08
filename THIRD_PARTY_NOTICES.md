# Third-Party Notices

Sensifai SensiOS Community Core integrates third-party packages and runtime components listed below, observed directly from workspace lockfiles, `deploy/requirements.community.txt`, `web/package-lock.json`, and container definitions.

> **Important License Transparency Note:** `psycopg` and `psycopg-binary` (`3.3.10`) are distributed under `LGPL-3.0-only`. Legal counsel review tracks final distribution and open-source release sign-off in [docs/legal/third-party-components.md](docs/legal/third-party-components.md).

## Python Runtime & SDK Dependencies

| Package | Version (Observed) | Declared License | Usage Role |
|---|---:|---|---|
| `fastapi` | `0.165.2` | MIT | Control Plane REST/SSE HTTP framework |
| `uvicorn` | `0.56.0` | BSD-3-Clause | ASGI server |
| `starlette` | `1.10.0` | BSD-3-Clause | ASGI toolkit |
| `sse-starlette` | `3.7.1` | BSD-3-Clause | Server-Sent Events streaming |
| `mcp` / `mcp-types` | `2.3.0` | MIT | Official Model Context Protocol SDK |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` | MIT | Schema validation & settings |
| `sqlalchemy` | `2.1.10` | MIT | Async DB engine & PostgreSQL session wiring |
| `alembic` | `1.20.1` | MIT | PostgreSQL schema & RLS migrations |
| `psycopg` / `psycopg-binary` | `3.3.10` | **LGPL-3.0-only** | PostgreSQL driver (`DYNAMICALLY LOADED`, external DB client) |
| `cryptography` | `50.0.2` | Apache-2.0 OR BSD-3-Clause | TLS 1.3 mTLS X.509 & Ed25519 / RSA primitives |
| `PyJWT` | `2.15.1` | MIT | OIDC RS256 / JWKS JWT verification |
| `httpx` | `0.28.1` | BSD-3-Clause | Outbound adapter & Edge HTTP/mTLS transport |
| `mcap` | `1.7.0` | MIT | Canonical MCAP telemetry recording & CRC reads |
| `opentelemetry-api` | `1.46.1` | Apache-2.0 | Tracing instrumentation APIs |
| `structlog` | `25.5.0` | MIT OR Apache-2.0 | Structured logging |
| `certifi` | `2026.11.20` | **MPL-2.0** | CA root certificate bundle |
| `lz4` / `zstandard` | `4.4.5` / `0.26.0` | BSD-3-Clause | Compression bindings for MCAP/wheel tooling |

## Web Console Dependencies (`web/package.json` Non-Dev)

| Package | Declared Range | Resolved License | Role |
|---|---:|---|---|
| `react` / `react-dom` | `^19.0.0` | MIT | UI runtime |
| `react-router-dom` | `^7.4.0` | MIT | SPA routing |
| `lucide-react` | `^1.88.0` | ISC | UI icons |
| `tailwindcss` / `@tailwindcss/vite` | `^4.0.17` | MIT | Build-time utility CSS framework |

## Container & External Protocol Ecosystems (Separate Containers / Services)

- **PostgreSQL 17 (`postgres:17-alpine`)** — PostgreSQL License (external database container)
- **Keycloak 26.8.2 (`quay.io/keycloak/keycloak:26.8.2`)** — Apache-2.0 (optional local IdP container)
- **SeaweedFS (`chrislusf/seaweedfs`)** — Apache-2.0 core (optional S3 archive container)
- **ROS 2 (`ros:lyrical-ros-base`, `ros:jazzy-ros-base`, `ros:humble-ros-base`)** — Apache-2.0 / BSD (external ROS 2 containers)
- **ROS 1 (`ros:noetic-ros-base`)** — BSD / mixed OSS (isolated compatibility container only; EOL May 2025)
- **External Integrations Referenced (Not Bundled):** `eProsima Fast DDS` (Apache-2.0), `Eclipse Cyclone DDS` (EPL-2.0 OR EDL-1.0), `Eclipse Zenoh` (EPL-2.0 OR Apache-2.0), `foxglove_bridge` (MIT), `ros2_medkit` (Apache-2.0), `Open-RMF` (Apache-2.0), `VDA 5050` (Open Spec), `ISO 21423:2026` (ISO interoperability standard).
