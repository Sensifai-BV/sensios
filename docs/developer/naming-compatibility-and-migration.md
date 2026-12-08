# Technical Identifier Compatibility & Migration Plan (`robotops` -> `sensios`)

To avoid breaking active integrations, API routes, database roles, and published package metadata during the `1.0.0-rc.1` transition to **SensiOS**, runtime technical identifiers remain backward-compatible across `Sensifai-BV/sensios` and `Sensifai-BV/sensios-enterprise`:

| Surface | Preserved Technical Identifier (`1.0.0-rc.1`) | Target Future Major Release (`2.0`) Migration Path |
|---|---|---|
| Python packages & imports | `robotops_contracts`, `robotops`, `robotops_edge`, `robotops_adapter_sdk`, `robotops_sim`, `robotops_telemetry`, `robotops_ros2`, `robotops_ros1_bridge`, `robotops_fleet`, `robotops_enterprise` | Introduce thin `sensios.*` compatibility re-export shims with deprecation warnings across a 1.x minor cycle before swapping primary distribution names |
| CLI binaries | `robotops`, `robotops-edge`, `robotops-mcp-stdio`, `robotops-export-contracts`, `robotops-enterprise` | Add `sensios`, `sensios-edge`, `sensios-enterprise` alias scripts alongside `robotops*` before deprecation |
| Entry-point plugin group | `robotops.plugins` (`enterprise`) | Support probing both `sensios.plugins` and `robotops.plugins` during upgrade bridge window |
| Environment variables | `ROBOTOPS_*` (`ROBOTOPS_EDITION`, `ROBOTOPS_DATABASE_URL`, etc.) | Support `SENSIOS_*` precedence with fallback to legacy `ROBOTOPS_*` via Pydantic `AliasChoices` |
| PostgreSQL database & role | Database `robotops`, runtime role `robotops_app` | Preserve existing DB names/roles on upgrade; new greenfield major installs can opt into configurable role/db naming |
| SPIFFE SAN trust domain | `spiffe://robotops/{org}/{site}/{gw}` | Dual-accept `spiffe://sensios/...` and `spiffe://robotops/...` during edge cert rotation |
| REST API paths | `/api/v1/orgs/...`, `/api/v1/edge/sync`, `/api/v1/meta/edition` | Vendor-neutral routes remain stable (`/api/v1/...`) across `SensiOS` branding |
