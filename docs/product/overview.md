# Product Overview — SensiOS (*by Sensifai*)

**SensiOS** (*One Platform. Every Robot.*) is Sensifai's **Robotics Operations Platform** bridging autonomous robots, edge compute gateways, AI/MCP agents, operator teams, and simulation pipelines across heterogeneous fleets.

SensiOS is **not** a low-level real-time kernel or hardware embedded RTOS. Hard real-time actuator loops (`ros2_control`) and certified functional safety controllers (`ISO 13849 PLd` / `IEC 61508 SIL 2+` Safety PLCs, hardwired E-stops) operate underneath SensiOS in physical **Zone 3**. SensiOS orchestrates, authorizes, records, and reconciles supervisory robotics operations safely above that boundary.

## Core Problems Addressed

1. **Fragmented Multi-Distro Fleets:** Bridges modern LTS ROS 2 distributions (`Lyrical`, `Jazzy`, `Humble`) alongside legacy `ROS 1 Noetic` robots locked to EOL Python 3.8 via ABI-isolated container bridges (`EdgeVLA-ROS` HTTP/JSON pattern + Protobuf contract alignment).
2. **Unsafe AI / Agent Tooling:** Replaces raw, unbounded topic publishing (`publish_any_topic`) with an OAuth 2.1 RS `mcp==2.3.0` Gateway defaulting to `read-only`, wrapping telemetry strings as untrusted data, enforcing operational velocity/zone bounds, and gating high-risk mutations behind single-use SHA-256 human approvals.
3. **Blind Retries on Physical Disconnection:** Eliminates dangerous duplicate non-idempotent motion/actuation retries across flaky factory Wi-Fi or WAN links through explicit `OUTCOME_UNKNOWN` -> `RECONCILIATION_REQUIRED` FSM transitions, monotonic `fencing_token` leases, and Zone 2 SQLite WAL persistence.
4. **Enterprise Multi-Tenant Governance:** Models `Organization -> Workspace (sim/stg/prod) -> Site -> Fleet -> Robot`, `Teams`, hybrid RBAC+ABAC, Last-Owner (`409`) protection, and PostgreSQL 17 `FORCE ROW LEVEL SECURITY` isolation across every API and artifact path.

Next: Explore the [Surfaces & Editions Matrix](surfaces-and-editions.md) and [Architecture Overview](../architecture/overview.md).
