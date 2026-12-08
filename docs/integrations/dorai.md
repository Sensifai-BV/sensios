# DORAI Voice Front-End Integration Guide

- **External Ecosystem:** `https://github.com/Sensifai-BV/dorai` (external ROS 2 audio/intent pipeline; zero external source files or ONNX/ORT weights are bundled in `Sensifai-BV/sensios`).
- **Integration Status:** **`PLANNED` / Architectural Integration Guide** (`dorai` nodes are NOT bundled in `sensios`).

## DORAI Architecture Overview

DORAI is an independent Sensifai ROS 2 real-time microphone-array voice front-end, streaming ASR (`sherpa-onnx` + NVIDIA Nemotron adapter support), direction-of-arrival (`doa_mod`), intent planner (`intent_mod`), and virtual acoustic simulator (`dorai_simulator` + `simulator/acoustic` via `pyroomacoustics`).

Key upstream ROS 2 topics observed:
- Audio pipeline: `/dorai_raw_audio`, `/dorai_clean_audio`, `/voice_mod/diagnostics`
- Speech & transcripts: `/dorai_partial_transcript`, `/dorai_transcript`
- Direction-of-arrival: `/dorai_doa`, `/dorai_doa/state`, `/dorai_doa/human`, `/doa_mod/diagnostics`
- Plan & speech output: `/dorai_plan`, `/dorai_say`, `/dorai_stop`

## How DORAI Integrates Safely with SensiOS

1. **Wrap `/dorai_plan` into Validated `MissionSpec` Payloads:** Any robot plan emitted by `intent_mod` on `/dorai_plan` should be converted at the Zone 2 adapter boundary into a schema-validated `MissionSpec` (`StepSpec` with explicit `idempotent` flag & bounded velocity/zones) before execution.
2. **Preserve Deterministic Stop Precedence (`/dorai_stop`):** Route `/dorai_stop` directly to ROS 2 action cancellation (`POST /api/v1/orgs/{org_id}/missions/{mission_id}/cancel` or E-Stop assertion) bypassing approval queues.
3. **Audit & Telemetry Correlation:** Capture `/dorai_transcript`, `/dorai_plan`, and `/dorai_doa` diagnostic topics alongside robot odometry in MCAP recordings (`robotops_telemetry`) without bundling DORAI's external ONNX/ORT runtime inside SensiOS Control Plane images.
