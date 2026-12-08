# MCP Tools & Auth Reference

Defined in [services/control_api/src/robotops/mcp/gateway.py](../../services/control_api/src/robotops/mcp/gateway.py) on `mcp==2.3.0` (`MCPServer`).

## Exposed MCP Tools (`8`)

| Tool Name | Arguments | Required Scope / Guard | Behavior |
|---|---|---|---|
| `list_sites_and_robots` | — | `Permission.ROBOT_READ` | Returns sanitized robot list strictly filtered to caller `org_id` + workspace scope with truthful `capability_status` |
| `get_robot_diagnostics` | `robot_id: str` | `Permission.ROBOT_READ` + org/site scope | Probes stored readiness, `freshness_ms`, `ros_domain_id`, appends audit record |
| `propose_mission` | `robot_id`, `capability_id`, `params`, `idempotency_key` | `Permission.MISSION_CREATE` + `!read_only` + `enforce_mcp_mutation_guard` | Creates `PENDING_APPROVAL` mission with SHA-256 `approval_digest_sha256` (no immediate actuation!) |
| `get_mission_status` | `mission_id: str` | Caller org check (`assert_api_org_match`) | Returns current FSM state and metadata |
| `cancel_mission` | `mission_id: str`, `reason: str` | `Permission.MISSION_CANCEL` (safety-exempt) | Transitions mission to `CANCELLED` within caller org |
| `trigger_emergency_stop` | `robot_id: str`, `reason: str` | `Permission.ROBOT_ESTOP` (safety-exempt) | Immediately records E-stop assertion + audit event |
| `start_sim_validation` | `robot_id: str`, `scenario: str = "waypoint_nav"` | Caller org check + `!read_only` | Queues simulation validation run (`QUEUED`) |
| `inspect_audit_chain` | — | `Permission.AUDIT_READ` (safety-exempt) | Verifies SHA-256 audit hash-chain integrity for caller org |

## Authentication & Transport Details

- **Streamable HTTP (`create_mcp_http_app`):** Mounted at `/mcp` (`stateless_http=True`, `json_response=True`) with `RobotOpsTokenVerifier` verifying `iss`, `aud`, and `resource_server_url` (`OIDCJWKSVerifier`), plus `TransportSecuritySettings` host protection.
- **Note on Resources/Prompts:** MCP server exposes the 8 `@mcp.tool()` tools above in `1.0.0-rc.1`; separate `@mcp.resource()` and `@mcp.prompt()` handlers are `PLANNED` (`mcp-gateway` v1 focuses on tool governance).
