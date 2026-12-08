# `ros2_medkit` (SOVD) & `foxglove_bridge` Integration

- **Status:** `IMPLEMENTED` (manifest descriptor & URL configuration in `robotops_ros2.profile.build_diagnostics_manifest()`) / Live multi-node SOVD/Foxglove hardware telemetry streaming `EXPERIMENTAL` (not part of headless CI container checks).

## What Is Implemented in Code

In [adapters/ros2/src/robotops_ros2/profile.py](../../adapters/ros2/src/robotops_ros2/profile.py), `build_diagnostics_manifest()` generates a structured diagnostics descriptor per ROS 2 robot (`Lyrical`, `Jazzy`, `Humble`):

- **`medkit` (`ros2_medkit` — Apache-2.0):** Configures REST endpoint (default `http://127.0.0.1:8085/api/v1`) advertising `"node_health"`, `"param_inspect"`, and `"log_tail"` SOVD integration points.
- **`foxglove_bridge` (MIT):** Configures WebSocket streaming URL (default `ws://127.0.0.1:8765`) for live high-rate topic telemetry without serializing raw image/point-cloud payloads through Control Plane REST JSON loops.
- Exposed alongside adapter health via `GET /api/v1/orgs/{org_id}/diagnostics`.

## Important Honesty Note

SensiOS does not vendor C++ `ros2_medkit` or `foxglove_bridge` source code inside `Sensifai-BV/sensios`; operators run them alongside robot ROS 2 stacks and attach endpoints cleanly per site/robot. Live automated end-to-end tests against a running `ros2_medkit` REST daemon or live `foxglove_bridge` WebSocket stream have not yet been executed in CI (`EXPERIMENTAL`).
