# Open-Core Boundary Specification

SensiOS separates Community Core (`Sensifai-BV/sensios`) from commercial extensions (`Sensifai-BV/sensios-enterprise`) using strict architectural and automated verification boundaries.

## Source & Runtime Boundary Rules

1. **Zero Upstream Coupling:** Nothing in `Sensifai-BV/sensios` (`packages/`, `sdk/`, `services/`, `adapters/`, `web/`) imports `robotops_enterprise` or reads Enterprise source files.
2. **Safety Never Gated:** Both editions share the identical Core mission state machine, operational envelope guard, emergency stop paths (`robot.estop`), cancellation (`mission.cancel`), uncertainty reconciliation (`mission.reconcile`), and audit log verification (`audit.read`).
3. **Extension Mechanism (`robotops.plugins`):**
   - Control API inspects `importlib.metadata.entry_points(group="robotops.plugins")` (`ep.name == "enterprise"`) only when `ROBOTOPS_EDITION=enterprise`.
   - Without an Enterprise plugin installed, `ROBOTOPS_EDITION=enterprise` fails closed with `RuntimeError`.
   - Under `ROBOTOPS_EDITION=community`, calls to `/api/v1/orgs/{org_id}/enterprise/*` fail closed with HTTP `403` (`EditionRequiredError`).
4. **Automated Enforcement:**
   - [scripts/check_boundaries.py](../../scripts/check_boundaries.py) blocks `robotops_enterprise`, proprietary Dockerfile/folder leaks, live `.env` files, secrets, binary weights, font binaries, and workstation path leaks across `sensios`.
   - [tests/unit/test_community_enterprise_boundary.py](../../tests/unit/test_community_enterprise_boundary.py) asserts `importlib.util.find_spec("robotops_enterprise") is None` and zero schema/TS contract drift.

## Ownership Map Across Both Repositories

| Capability / Component | Repository | Edition Availability | Implementation Evidence |
|---|---|---|---|
| Canonical Contracts, 16-FSM, Schemas, TS, Proto | `Sensifai-BV/sensios` | Community + Enterprise | [packages/contracts/](../../packages/contracts/) |
| Adapter SDK (`EnvelopeSafetyGuard`, Conformance) | `Sensifai-BV/sensios` | Community + Enterprise | [sdk/robotops-adapter-sdk/](../../sdk/robotops-adapter-sdk/) |
| Control API, PG 17 RLS, RBAC/ABAC, Audit Chain | `Sensifai-BV/sensios` | Community (quota-bounded) + Enterprise | [services/control_api/](../../services/control_api/) |
| Zone 2 Edge Gateway (`EdgeWALStore`, mTLS SPIFFE) | `Sensifai-BV/sensios` | Community + Enterprise (shared Core) | [services/edge_gateway/](../../services/edge_gateway/) |
| ROS 2 (Lyrical/Jazzy/Humble) & Isolated ROS 1 Noetic | `Sensifai-BV/sensios` | Community + Enterprise | [adapters/](../../adapters/) |
| Fleet Interop (`VDA 5050`, `ISO 21423`, `Open-RMF` adapters) | `Sensifai-BV/sensios` | Community + Enterprise (protocol adapters) | [adapters/fleet/](../../adapters/fleet/) |
| MCAP Telemetry + Org S3 SigV4 Archive + Sim Runner | `Sensifai-BV/sensios` | Community + Enterprise | [services/telemetry_worker/](../../services/telemetry_worker/), [services/sim_runner/](../../services/sim_runner/) |
| MCP Gateway (`mcp==2.3.0` HTTP + STDIO, read-only default) | `Sensifai-BV/sensios` | Community + Enterprise | [services/control_api/src/robotops/mcp/](../../services/control_api/src/robotops/mcp/) |
| Web Console (`React 19 + Vite 6 + Tailwind v4`) | `Sensifai-BV/sensios` | Community + Enterprise | [web/](../../web/) |
| 4-Eyes Approval Policy (`Approver != Requester`) | `Sensifai-BV/sensios-enterprise` | Enterprise only | `robotops_enterprise.approvals.four_eyes` |
| SCIM 2.0 Directory Adapter (`EnterpriseSCIMDirectory`) | `Sensifai-BV/sensios-enterprise` | Enterprise only | `robotops_enterprise.iam.saml_scim` |
| Ed25519 Offline License (`*.lic.jws` challenge & verify) | `Sensifai-BV/sensios-enterprise` | Enterprise only | `robotops_enterprise.license.offline_lic` |
| Gatekeeper Billing Webhook & Usage Outbox Adapter | `Sensifai-BV/sensios-enterprise` | Enterprise only | `robotops_enterprise.billing.gatekeeper` |
| Enterprise Self-Host CLI, Compose HA, Dockerfile & Helm | `Sensifai-BV/sensios-enterprise` | Enterprise only | `robotops_enterprise.selfhost.cli`, `deploy/enterprise/` |
