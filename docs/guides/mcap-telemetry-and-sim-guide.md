# MCAP Telemetry, S3 Archive & Simulation Guide

## Telemetry Recording & NVMe Ring Buffer (`robotops-telemetry-worker`)

- `record_telemetry_mcap()` writes schema-typed JSON records (`robotops.telemetry.Frame`) into `.mcap` files (`mcap==1.7.0`) and returns exact `size_bytes` and `sha256`.
- `read_mcap_messages()` decodes `.mcap` archives with strict `validate_crcs=True`.
- `RingBufferSpool` caps local disk consumption (`max_bytes`, `max_files`) by evicting oldest segments cleanly before NVMe saturation.
- `OrgIsolatedObjectArchive` uploads to S3-compatible `SeaweedFS` (via SigV4 or dev HTTP endpoint) OR local POSIX root under strict keys `orgs/{org_id}/sites/{site_id}/robots/{robot_id}/{filename}`.

## Deterministic Kinematics Sim & `.safetensors` Guard (`robotops-sim-runner`)

- `run_kinematics_scenario()` executes a deterministic 2D unicycle waypoint scenario (`SimScenarioSpec`) writing optional `/sim/odom` `.mcap` flight traces.
- `validate_safetensors_artifact()` permits **only** `.safetensors` files with valid JSON tensor headers (`<= 10 MB` header limit) and actively inspects binary headers to block renamed PyTorch `.pt`/`.pth` ZIP archives (`PK\x03\x04`) and Python pickle byte streams (`0x80`).

Verified in `tests/integration/test_telemetry_fleet_sim.py` against `chrislusf/seaweedfs:latest` and headless `frasky_test:latest` Gazebo container probe (`AC-08` & `AC-15` in Playwright).
