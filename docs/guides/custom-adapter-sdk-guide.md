# Custom Adapter SDK Guide (`robotops-adapter-sdk`)

Implement new robot hardware or middleware bridges against the `RobotOpsAdapter` abstract interface without touching Control Plane code.

## Adapter Interface ([base.py](../../sdk/robotops-adapter-sdk/src/robotops_adapter_sdk/base.py))

Every adapter implements four async primitives matching [robotops_adapter.proto](../../packages/contracts/proto/robotops_adapter.proto) and JSON HTTP `/v1/...` routes:

1. `health_probe() -> AdapterHealthResponse` (`GET /v1/health`)
2. `execute_step(request: AdapterExecuteRequest) -> AdapterStepStatusResponse` (`POST /v1/steps/execute`)
3. `get_step_status(step_correlation_id: str) -> AdapterStepStatusResponse` (`GET /v1/steps/{correlation_id}`)
4. `cancel_step(step_correlation_id: str, reason: str) -> AdapterCancelResponse` (`POST /v1/steps/{correlation_id}/cancel`)

## Running Automated SDK Conformance

Wrap any HTTP adapter endpoint with `HttpAdapterClient` and validate safety envelope enforcement, `NaN`/`Inf` rejection, `/cmd_vel` bypass refusal, stale sensor blocking, and cancel handling via:

```bash
.venv/bin/robotops conformance --adapter-url http://127.0.0.1:19220 --robot-id rob-1
```

Or invoke `run_adapter_conformance_suite()` programmatically inside `pytest` (see `tests/integration/test_ros2_and_ros1_adapters.py` and `tests/integration/test_telemetry_fleet_sim.py`).
