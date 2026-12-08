# Roadmap & Explicitly Excluded Scope

## Current Release Baseline (`1.0.0-rc.1`)

SensiOS `1.0.0-rc.1` establishes the core Control Plane, Zone 2 Edge WAL Gateway, ROS 2 (`Lyrical`/`Jazzy`/`Humble`) and isolated ROS 1 (`Noetic`) adapters, MCP `2.3.0` Gateway, Fleet interoperability translators, MCAP + S3 telemetry archive, deterministic 2D simulation + `.safetensors` weight guard, and Playwright-verified Web Console.

## Explicitly Excluded / Non-Supported in SensiOS

| Item | Status | Reason |
|---|---|---|
| **ROS 2 Kilted Kaiju (STS)** | `NOT SUPPORTED` | Short-term non-LTS distribution rejected explicitly in `get_distro_profile()` (`ValueError`) and contract schema docs |
| **Unbounded Raw Topic Publishing (`publish_any_topic`)** | `NOT SUPPORTED` | Violates operational policy governance; raw `/cmd_vel` bypass blocked by `EnvelopeSafetyGuard` |
| **Auto-Retry on `OUTCOME_UNKNOWN` / Non-Idempotent Failure** | `NOT SUPPORTED` | Enforced impossible in `assert_transition()` and `can_auto_retry()` (`fsm.py`) |
| **Control-Loop Servoing (`100 Hz–1 kHz ros2_control`)** | `NOT SUPPORTED` | Hard real-time actuation stays in Zone 3 on-robot controllers (`PREEMPT_RT` / Safety PLCs) |
| **Unverified PyTorch Pickle Weights (`.pt`, `.pth`, `.pkl`)** | `NOT SUPPORTED` | Rejected by `validate_safetensors_artifact()` including extension + magic-byte inspection |
| **Dual Kafka + NATS Brokers / MinIO CE / AGPL Garage** | `NOT SUPPORTED` | Excluded per architecture & license hygiene rules (`SeaweedFS` S3 + PG outbox used in `1.0.0-rc.1`) |

## Planned Post-`1.0.0-rc.1` Capabilities (`PLANNED` / `EXPERIMENTAL`)

- **NATS JetStream Multi-Site Wan Bus & ClickHouse Rollups (`PLANNED`):** Deferred behind scale triggers when single-cluster PostgreSQL outbox/telemetry saturates (architecture roadmap).
- **OPC 40010-1 / SRCI Industrial Arm PLC Cell Connectors (`PLANNED`):** Deferred to ecosystem partner extension milestones.
- **Full Embedded Browser 3D Point-Cloud Canvas (`Rerun` / `Lichtblick`) (`PLANNED`):** Current Studio Web UI decodes and inspects structured MCAP frames and telemetry JSON; embedded 3D scene canvas integration is not yet wired into `web/`.
- **WebRTC `LiveKit` Low-Latency Teleoperation (`PLANNED`):** Documented in design specs; no LiveKit SDK or WebRTC signaling endpoints are implemented in `1.0.0-rc.1`.
- **Full Native SAML 2.0 XML Assertion Consumer (`PLANNED`):** Currently delegated to OIDC/Keycloak brokering (`deploy/keycloak-realm.json`), while `sensios-enterprise` provides SCIM 2.0 JSON payload-to-role mapping.
- **`Rugix` A/B OS Partition OTA Daemon (`EXPERIMENTAL` / Interface Only):** `robotops-enterprise ota-status` currently returns a static parked status (`{"provider": "rugix", "status": "parked_in_v1"}`); live partition flashing is intentionally inactive.
