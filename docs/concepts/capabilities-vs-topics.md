# Capabilities vs. Raw Topics (Truthful Readiness)

A ROS topic appearing in graph listings does **not** prove an underlying controller is alive, responsive, or safe to command.

## Deterministic Capability Status Computation

`compute_truthful_capability_status()` in [packages/contracts/src/robotops_contracts/canonical.py](../../packages/contracts/src/robotops_contracts/canonical.py) evaluates live adapter probes before advertising any capability as callable:

1. If `ros_ok` (topic or endpoint present) is false OR `active_health_ping_ok` is false -> **`UNAVAILABLE`**.
2. If `freshness_ms > max_stale_ms` -> **`UNAVAILABLE`** (triggers pre-dispatch rejection in `EnvelopeSafetyGuard` and `PolicyDecisionEngine`).
3. Only when both live health ping responds cleanly and telemetry lag falls within `max_stale_ms` -> **`AVAILABLE`** (or **`DEGRADED`** when explicitly flagged).

## Linux `ROS_DOMAIN_ID` Ephemeral Port Safety Check

`is_linux_safe_domain_id(domain_id)` flags unsafe ROS 2 DDS domain IDs outside Linux safe bounds (`0 <= domain_id <= 101`) to avoid DDS participant port collisions with Linux ephemeral ports (`32768–60999`).
