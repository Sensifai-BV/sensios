# Canonical Contracts Schema Reference

All canonical contract definitions live in [packages/contracts/](../../packages/contracts/) (`CONTRACT_VERSION` = `1.0.0` baseline).

## Exported JSON Schemas (`packages/contracts/schemas/`)

- `CanonicalRobot.schema.json` — Identity (`robot_id`, `org_id`, `workspace_id`, `site_id`, `fleet_id`, `gateway_id`), `MiddlewareKind` (`ros2_lyrical` | `ros2_jazzy` | `ros2_humble` | `ros1_noetic` | `vda5050_v3` | `iso21423` | `open_rmf`), `ros_domain_id`, `telemetry_freshness_ms`, `estop_asserted`, `OperationalEnvelope`, and `CapabilityDescriptor[]`
- `CapabilityDescriptor.schema.json` — `capability_id`, `supported_modes`, `risk_class`, `status`, `idempotent`, `timeout_s`, `max_stale_ms`, `NativeROSBinding`
- `MissionSpec.schema.json` & `StepEnvelope.schema.json` — Bounded step list with `step_correlation_id`, `fencing_token`, `mux_cmd_topic`, `clock_source`
- `MissionFSM.json` — Canonical 16 states & exact allowed transitions
- `ApprovalRequest.schema.json`, `EvidenceBundle.schema.json`, `PolicyDecisionLog.schema.json` — Single-use SHA-256 approvals, MCAP hashes, tamper-evident decision audit entries
- `AdapterHealthResponse.schema.json`, `AdapterExecuteRequest.schema.json`, `AdapterStepStatusResponse.schema.json`, `AdapterCancelResponse.schema.json`

## Protobuf & TypeScript Bindings

- TypeScript: [packages/contracts/ts/contracts.ts](../../packages/contracts/ts/contracts.ts)
- Protobuf / gRPC Service Definition: [packages/contracts/proto/robotops_adapter.proto](../../packages/contracts/proto/robotops_adapter.proto) (`sensifai.robotops.adapter.v1.RobotAdapterService`, `PLANNED` binary gRPC transport alongside `VERIFIED` JSON/HTTP RPCs).
