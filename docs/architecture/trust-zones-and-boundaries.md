# Three Trust Zones & Boundaries

SensiOS enforces strict trust boundaries between Cloud/Control, Factory Edge, and Certified Functional Safety Hardware.

| Zone / Boundary | Components | Security & Safety Guarantees | Enforcement Code |
|---|---|---|---|
| **Zone 1 (Control Plane)** | `robotops-control`, PostgreSQL 17, SeaweedFS S3, `mcp` Gateway, Web Console | Authenticated OIDC/JWKS (`OIDCJWKSVerifier`), PG 17 `FORCE ROW LEVEL SECURITY` (`app.current_org_id`), SHA-256 single-use human approvals, hash-chained `PolicyDecisionLog` | [services/control_api/](../../services/control_api/) |
| **Boundary 1 (WAN / Factory Perimeter)** | Outbound HTTPS/mTLS from `EdgeGatewayAgent` (`/api/v1/edge/sync`) | Zero inbound TCP ports required on factory network; TLS 1.3 minimum with ECDSA/X.509 `spiffe://` SAN client identity binding `(org_id, site_id, gateway_id)` | [services/edge_gateway/src/robotops_edge/mtls.py](../../services/edge_gateway/src/robotops_edge/mtls.py) |
| **Zone 2 (Edge Operations Zone)** | `EdgeWALStore`, `EdgeGatewayAgent`, ROS 2 Adapter, Isolated ROS 1 Noetic Container, Fleet Translators | `PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL;`, monotonic `fencing_token`, pre-dispatch `EnvelopeSafetyGuard`, continues active missions cleanly on WAN drop | [services/edge_gateway/src/robotops_edge/](../../services/edge_gateway/src/robotops_edge/) |
| **Boundary 2 (Hardware Safety Wall)** | Supervisory ROS Actions (`Trigger`, bounded `Twist`, `mux_cmd_topic`) | Blocks NaN/Inf velocities (`validate_finite_float`), enforces `max_linear_mps` / `max_angular_rps` / `allowed_zones`, blocks direct `/cmd_vel` bypass when `mux_cmd_topic` is set, refuses dispatch when `estop_asserted != "false"` or `freshness_ms > max_stale_ms` | [sdk/robotops-adapter-sdk/src/robotops_adapter_sdk/base.py](../../sdk/robotops-adapter-sdk/src/robotops_adapter_sdk/base.py) |
| **Zone 3 (Hardware & Functional Safety)** | Safety PLCs (`PLd`/`SIL 2+`), hardwired E-Stops, OEM torque/laser scanners | **External to SensiOS.** Physical safety interlocks operate independently below software | See [Functional Safety Boundary](../safety/functional-safety-boundary.md) |
