# Operational Envelopes & Emergency Stop Governance

## Pre-Dispatch Safety Envelope (`EnvelopeSafetyGuard`)

Before any adapter executes a step, [sdk/robotops-adapter-sdk/src/robotops_adapter_sdk/base.py](../../sdk/robotops-adapter-sdk/src/robotops_adapter_sdk/base.py) and `PolicyDecisionEngine` verify:

- **Active Health & Freshness:** `active_health_ping_ok` must be `True` and `freshness_ms <= max_stale_ms`.
- **Software E-Stop Check:** `health.estop_asserted` MUST equal `"false"` (`"true"` or `"unknown"` blocks motion dispatch cleanly).
- **Finite Float Validation:** `validate_finite_float()` rejects `NaN` and `±Inf` across `linear_mps`, `angular_rps`, `x_m`, `y_m`, `z_m`, `yaw_rad`, and `duration_s`.
- **Speed & Zone Bounds:** Rejects `abs(linear_mps) > envelope.max_linear_mps`, `abs(angular_rps) > envelope.max_angular_rps`, and zones outside `envelope.allowed_zones`.
- **Mux Topic Protection:** Blocks parameters attempting direct raw `/cmd_vel` injection when `mux_cmd_topic` (such as `/kb_teleop/cmd_vel`) is configured.

## Safety-Exempt Actions (`SAFETY_EXEMPT_ACTIONS`)

Defined in [services/control_api/src/robotops/iam/quotas.py](../../services/control_api/src/robotops/iam/quotas.py), `robot.estop`, `mission.cancel`, `mission.reconcile`, and `audit.read` are **permanently exempt** from Community quota limits and Enterprise billing suspensions. Asserting software E-Stop cancels any queued/running mission cleanly and requires explicit `POST /api/v1/orgs/{org_id}/robots/{robot_id}/estop/clear` before subsequent motion.
