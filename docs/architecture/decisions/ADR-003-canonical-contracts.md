# ADR-003: Canonical Contracts, Schemas & Adapter RPC

- **Status:** `VERIFIED` / Active Baseline (`1.0.0-rc.1`)
- **Context:** Heterogeneous robots (`ROS 2 Lyrical/Jazzy/Humble`, `ROS 1 Noetic`, `VDA 5050`, `ISO 21423`, `Open-RMF`) expose incompatible topics, frames, and action statuses, while unconstrained `/cmd_vel` / `publish_any_topic` patterns cause safety hazards.
- **Decision:** Standardize every robot and mission contract under `packages/contracts/` (`robotops-contracts`), exporting synchronized Pydantic v2 models, 12 JSON Schemas (`packages/contracts/schemas/`), strict TypeScript interfaces (`packages/contracts/ts/contracts.ts`), and Protobuf service definitions (`packages/contracts/proto/robotops_adapter.proto`). Reject non-finite floats (`NaN`/`Inf`) and enforce `mux_cmd_topic`, `fencing_token`, and explicit `idempotent` flags.
- **Consequences:** Automated conformance (`run_adapter_conformance_suite`) and CI drift checks (`test_checked_in_contracts_match_code_generators`) guarantee contract parity across Zone 1, Zone 2, and UI.
