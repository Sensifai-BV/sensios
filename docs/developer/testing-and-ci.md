# Testing & CI Matrix

## Test Categories (`tests/` & `web/tests/`)

| Suite | Scope | Dependencies | CI Execution (`ubuntu-24.04`) |
|---|---|---|---|
| `tests/unit/` | Contracts, 16-FSM, Adapter SDK guard, ROS 1/2 translator, RBAC, Community/Enterprise boundary, schema codegen drift | Pure Python | Runs on every PR & push (`ci.yml`) |
| `tests/integration/test_policy_mission_control_api.py` | Control API mission lifecycle, SHA-256 approvals, policy engine | Pure Python ASGI | Runs on every PR & push (`ci.yml`) |
| `tests/integration/test_mcp_gateway_http_and_stdio.py` | MCP 2.3.0 Streamable HTTP + STDIO + OAuth checks | Pure Python | Runs on every PR & push (`ci.yml`) |
| `tests/integration/test_edge_wal_sigkill_and_mtls.py` | Edge SQLite WAL SIGKILL recovery + TLS 1.3 SPIFFE mTLS | Pure Python + subprocess | Runs on every PR & push (`ci.yml`) |
| `tests/integration/test_pg17_rls_and_keycloak.py` | Live `postgres:17-alpine` RLS & `quay.io/keycloak/keycloak:26.8.2` | Docker daemon + upstream images | Executed locally / host Docker runs |
| `tests/integration/test_ros2_and_ros1_adapters.py` | Live `ros:lyrical-ros-base`, `ros:jazzy-ros-base`, isolated `Noetic` | Docker daemon + ROS images | Executed locally / ROS host runs |
| `tests/integration/test_telemetry_fleet_sim.py` | MCAP, SeaweedFS S3, Fleet interop, `.safetensors` + local `frasky_test:latest` | Docker daemon + SeaweedFS + local Gazebo image | Executed locally on workstation with simulation image |
| `tests/integration/test_release_candidate_hardening.py` | PG 17 + ROS 2 + Edge WAL + MCAP + plugin-fail-closed check | Docker for PG/ROS subset | Non-Docker assertions run in `ci.yml`; full PG17+ROS2 suite run locally |
| `web/tests/robotops.e2e.spec.ts` & `acceptance.e2e.spec.ts` | Playwright + `axe-core` WCAG 2.0/2.1 AA across `AC-01`..`AC-15` | Node 24 + Python sandbox | Runs on every PR & push (`web-build-and-a11y` in `ci.yml`) |
| `scripts/check_boundaries.py` & `scripts/check_docs.py` | Repo boundaries, secret scan, npm GPL scan, Markdown link checks | Python 3.13 | Runs on every PR & push (`boundary-and-docs.yml`) |
