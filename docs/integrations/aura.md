# AURA Multi-Modal Integration Guide

- **External Ecosystem:** `https://github.com/Sensifai-BV/aura` (external ROS 2 stack; zero external source files or model weights are bundled in `Sensifai-BV/sensios`).
- **Integration Status:** **`PLANNED` / Architectural Integration Guide** (`EXPERIMENTAL` pattern — `aura_interfaces` runtime messages are NOT bundled in `sensios`).

## AURA Architecture Overview

AURA is an independent Sensifai ROS 2 multi-modal operator interaction stack composed of five ROS 2 packages (`aura_interfaces`, `aura_stt`, `aura_gesture`, `aura_intent`, `aura_tts`) plus optional `fiware/` ARISE middleware (`Orion-LD`, `TimescaleDB`, `Mintaka`, `Grafana`).

Key upstream ROS 2 topics observed:
- Speech & transcripts: `/aura_partial_transcript`, `/aura_transcript`, `/aura/stt/status`
- Gestures & camera: `/aura/gesture/intent`, `/aura/gesture/hypothesis`, `/aura/gesture/detections`, `/aura/gesture/status`, `/aura/camera/image_raw/compressed`
- Fused intent & speaker feedback: `/aura/intent/event` (`ACCEPT` / holds / safety stop/pause/cancel), `/aura/intent/status`, `/aura/speaker/say`, `/aura/speaker/speaking`, `/aura/speaker/status`
- Platform health: `/artaban/status`, `/artaban/environment`

## How AURA Integrates Safely with SensiOS

1. **Treat AURA Intents as Structured Proposals, Not Direct Actuators:** Bridge verified AURA `/aura/intent/event` decisions to SensiOS `POST /api/v1/orgs/{org_id}/missions` (or MCP `propose_mission`), enforcing SensiOS `EnvelopeSafetyGuard`, operational bounds, and single-use SHA-256 human confirmation before Zone 2 dispatch.
2. **Preempt Safety Stops Cleanly:** Map AURA immediate speech/gesture stop intents to SensiOS safety-exempt endpoints (`/api/v1/orgs/{org_id}/robots/{robot_id}/estop` or `/missions/{mission_id}/cancel`) alongside Zone 3 physical E-stops.
3. **Diagnostic & Evidence Sync:** Record `/aura/intent/event`, `/artaban/status`, and `/aura_transcript` slices via Zone 2 MCAP telemetry into tenant-isolated S3 (`orgs/{org_id}/sites/{site_id}/robots/{robot_id}/...`) rather than copying proprietary model weights into SensiOS.
