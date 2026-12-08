# `VDA 5050 v3.0`, `ISO 21423:2026` & `Open-RMF` Fleet Interoperability

- **Package:** `robotops-fleet-interop` ([adapters/fleet/src/robotops_fleet/interop.py](../../adapters/fleet/src/robotops_fleet/interop.py))
- **Status:** `VERIFIED` (adapter protocol contract translations & SDK conformance tested in `tests/integration/test_telemetry_fleet_sim.py`) · Live physical OEM AMR / physical building elevator integration `NOT VERIFIED`.

## Implemented Translators

| Adapter Class | Standard & Version | Role | Non-Safety Guarantee |
|---|---|---|---|
| `VDA5050v3InteropAdapter` | `VDA 5050` (`3.0.0`) | Stateful order (`headerId`, `orderId`, `nodes`, `edges`, yaw/pose) and step cancellation translation | `safety_certified=False`, carries `INTEROP_SAFETY_DISCLAIMER` |
| `ISO21423InteropAdapter` | `ISO 21423:2026` | Canonical interoperability task mapping (`iso21423.task@1.0.0`) | `safety_certified=False` |
| `OpenRMFInteropAdapter` | `Open-RMF` (`v2.x`) | Fleet task negotiation mapping (`rmf.go_to_place@1.0.0`) | `safety_certified=False`, `protocol_role="fleet_traffic_negotiation_only"` |

## Verified Behavior vs. Roadmap Gaps

- `test_fleet_interop_vda5050_iso21423_openrmf_explicitly_non_safety()` verifies all three adapters pass `run_adapter_conformance_suite()` and explicitly report `desc.safety_certified is False`.
- Live MQTT broker (`Mosquitto` / factory OEM dialected AMR hardware) and live multi-robot Open-RMF `free_fleet` Zenoh door/elevator corridors are **`PLANNED`** extensions outside current offline CI runs.
