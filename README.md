<p align="center">
  <img src="docs/assets/sensios-banner.png" alt="SensiOS by Sensifai — One Platform. Every Robot." width="100%" />
</p>

<p align="center">
  <img src="docs/assets/sensios-logo.png" alt="SensiOS Logo" width="72" />
</p>

# SensiOS

**by Sensifai** · **One Platform. Every Robot.**
*Category: Robotics Operations Platform* · *Version: `1.0.0-rc.1` (`1.0.0rc1`)*

> **Repository Status & Pre-Public Legal Gate:**
> `Sensifai-BV/sensios` is initialized as a **private** repository while Sensifai B.V. completes legal sign-off on candidate open-source licensing (`Apache-2.0`), contributor governance (`DCO` / `CLA`), and dependency distribution notices (`psycopg` `LGPL-3.0-only`). See [Licensing Matrix](docs/legal/licensing-matrix.md) and [Open-Source Readiness Checklist](docs/releases/open-source-readiness-checklist.md). No CI status badge is fabricated while repository visibility is private.

---

## Table of Contents

1. [Overview & Problem Statement](#1-overview--problem-statement)
2. [Product Surfaces](#2-product-surfaces)
3. [Capabilities & Verified Status Matrix](#3-capabilities--verified-status-matrix)
4. [Architecture Overview](#4-architecture-overview)
5. [Core Domain Abstractions](#5-core-domain-abstractions)
6. [Quick Start](#6-quick-start)
7. [Installation](#7-installation)
8. [Configuration Reference](#8-configuration-reference)
9. [End-to-End Operational Workflows](#9-end-to-end-operational-workflows)
10. [ROS 1 & ROS 2 Support Matrix](#10-ros-1--ros-2-support-matrix)
11. [Adapter SDK & Canonical Contracts](#11-adapter-sdk--canonical-contracts)
12. [Mission Engine & 16-State FSM](#12-mission-engine--16-state-fsm)
13. [Edge Gateway, Offline WAL & mTLS](#13-edge-gateway-offline-wal--mtls)
14. [Fleet Interop, Telemetry (MCAP) & Simulation](#14-fleet-interop-telemetry-mcap--simulation)
15. [MCP Gateway & AI Agent Governance](#15-mcp-gateway--ai-agent-governance)
16. [Security & Multi-Tenant Isolation](#16-security--multi-tenant-isolation)
17. [Functional Safety Boundaries & Standards Disclaimer](#17-functional-safety-boundaries--standards-disclaimer)
18. [SensiOS Studio Web Console](#18-sensios-studio-web-console)
19. [Community Edition vs. Enterprise Edition](#19-community-edition-vs-enterprise-edition)
20. [Self-Hosting Overview](#20-self-hosting-overview)
21. [Integrations & Prior Sensifai Systems (`AURA`, `DORAI`)](#21-integrations--prior-sensifai-systems-aura-dorai)
22. [REST API, CLI & Protobuf Index](#22-rest-api-cli--protobuf-index)
23. [Repository Layout](#23-repository-layout)
24. [Backward Compatibility & Identifier Migration Plan](#24-backward-compatibility--identifier-migration-plan)
25. [Testing & Acceptance Verification](#25-testing--acceptance-verification)
26. [Observability & Audit Verification](#26-observability--audit-verification)
27. [Operations, Backup & Restore](#27-operations-backup--restore)
28. [Release Engineering & CycloneDX SBOMs](#28-release-engineering--cyclonedx-sboms)
29. [Performance & Scaling Posture](#29-performance--scaling-posture)
30. [Known Limitations & Open Blockers](#30-known-limitations--open-blockers)
31. [Roadmap](#31-roadmap)
32. [Contributing](#32-contributing)
33. [Security Policy & EU CRA Disclosure](#33-security-policy--eu-cra-disclosure)
34. [Code of Conduct](#34-code-of-conduct)
35. [Licensing, Open-Core Boundaries & Third-Party Notices](#35-licensing-open-core-boundaries--third-party-notices)
36. [Support](#36-support)
37. [Changelog](#37-changelog)
38. [Documentation Hub & Attribution](#38-documentation-hub--attribution)

---

## 1. Overview & Problem Statement

**SensiOS** is an application and infrastructure **Robotics Operations Platform** engineered for mixed autonomous robot fleets across industrial labs, warehouses, and field deployments. It is **not** a real-time kernel or hardware embedded operating system; it governs supervisory coordination above hardware safety layers.

SensiOS addresses four structural failure modes common in robotics operations:
- **Middleware & Python Fragmentation:** Runs ROS 2 LTS distributions (`Lyrical`, `Jazzy`, `Humble`) alongside EOL ROS 1 `Noetic` robots isolated inside dedicated Python 3.8 containers (`0` `rospy` coupling in the Python 3.13 Control Plane).
- **Unsafe AI / LLM Control Loops:** Replaces unbounded raw `/cmd_vel` or `publish_any_topic` MCP anti-patterns with `read-only`-default tooling, `OperationalEnvelope` velocity/zone enforcement, untrusted-data sanitization, and single-use SHA-256 human approvals.
- **Blind Physical Retries After Timeout:** Prevents duplicate hazardous actuation by locking `OUTCOME_UNKNOWN` / `RECONCILIATION_REQUIRED` transitions and advancing monotonic lease `fencing_token` values across WAN disconnections.
- **Single-User Prototype IAM:** Models B2B `Organization -> Workspace -> Site -> Fleet -> Robot`, `Teams`, hybrid RBAC+ABAC, Last-Owner (`409`) protection, and fail-closed PostgreSQL 17 `FORCE ROW LEVEL SECURITY`.

## 2. Product Surfaces

| Surface | Repository Location | Role | Status |
|---|---|---|---|
| **SensiOS Community** | `Sensifai-BV/sensios` (`services/`, `web/`, `deploy/community/`) | Open-core control plane, single-site Compose, IAM, MCP, quotas | `VERIFIED` |
| **SensiOS Enterprise** | `Sensifai-BV/sensios-enterprise` (`enterprise/`, `deploy/enterprise/`) | Private commercial plugin: 4-eyes, SCIM 2.0 mapper, Ed25519 `.lic.jws`, Gatekeeper billing, Helm | `VERIFIED` *(via SPI)* |
| **SensiOS Edge** | [services/edge_gateway/](services/edge_gateway/) | Zone 2 outbound-only TLS 1.3 SPIFFE mTLS & SQLite WAL agent | `VERIFIED` |
| **SensiOS Fleet** | [adapters/fleet/](adapters/fleet/) | `VDA 5050 v3.0.0`, `ISO 21423:2026`, `Open-RMF` non-safety protocol adapters | `VERIFIED` |
| **SensiOS Missions** | [services/control_api/src/robotops/missions/](services/control_api/src/robotops/missions/) | 16-state durable FSM, lease fencing, reconciliation, MCAP evidence | `VERIFIED` |
| **SensiOS Studio** | [web/](web/) | React 19 + Vite 6 + Tailwind v4 operator & platform admin UI | `VERIFIED` |

Detailed breakdown: [docs/product/surfaces-and-editions.md](docs/product/surfaces-and-editions.md).

## 3. Capabilities & Verified Status Matrix

Status tags follow [docs/README.md](docs/README.md) rules strictly:

| Capability | Status | Evidence / Notes |
|---|---|---|
| Canonical schemas, 16-state FSM, TS & Protobuf contracts | `VERIFIED` | [test_contracts_fsm.py](tests/unit/test_contracts_fsm.py), [test_community_enterprise_boundary.py](tests/unit/test_community_enterprise_boundary.py) |
| Multi-tenant Org/Workspace/Site/Team PG 17 `FORCE RLS` + Last-Owner `409` | `VERIFIED` | [test_pg17_rls_and_keycloak.py](tests/integration/test_pg17_rls_and_keycloak.py), [0001_initial_multi_tenant_rls.py](services/control_api/src/robotops/infrastructure/migrations/versions/0001_initial_multi_tenant_rls.py) |
| Policy Engine, SHA-256 approvals, `OUTCOME_UNKNOWN` reconciliation | `VERIFIED` | [test_policy_mission_control_api.py](tests/integration/test_policy_mission_control_api.py) |
| Zone 2 Edge SQLite `WAL` (`FULL`) SIGKILL crash recovery & TLS 1.3 mTLS | `VERIFIED` | [test_edge_wal_sigkill_and_mtls.py](tests/integration/test_edge_wal_sigkill_and_mtls.py) |
| ROS 2 (`Lyrical`, `Jazzy`, `Humble`) + Isolated ROS 1 `Noetic` worker | `VERIFIED` | [test_ros2_and_ros1_adapters.py](tests/integration/test_ros2_and_ros1_adapters.py) |
| MCP Gateway (`mcp==2.3.0`) Streamable HTTP + STDIO + `read-only` default | `VERIFIED` | [test_mcp_gateway_http_and_stdio.py](tests/integration/test_mcp_gateway_http_and_stdio.py) |
| CRC-verified MCAP recording, NVMe `RingBufferSpool` & SeaweedFS S3 isolation | `VERIFIED` | [test_telemetry_fleet_sim.py](tests/integration/test_telemetry_fleet_sim.py) |
| Deterministic 2D kinematics sim + `.safetensors` pickle guard + Gazebo probe | `VERIFIED` | [test_telemetry_fleet_sim.py](tests/integration/test_telemetry_fleet_sim.py) |
| React 19 Studio Web Console (`axe-core` WCAG 2.0/2.1 AA + Playwright E2E) | `VERIFIED` | [robotops.e2e.spec.ts](web/tests/robotops.e2e.spec.ts), [acceptance.e2e.spec.ts](web/tests/acceptance.e2e.spec.ts) |
| `ros2_medkit` SOVD & `foxglove_bridge` endpoint manifests | `IMPLEMENTED` | Descriptor manifest in [profile.py](adapters/ros2/src/robotops_ros2/profile.py); live external daemons `EXPERIMENTAL` |
| Enterprise plugin failure isolation (`403` in Community / `RuntimeError` if missing) | `VERIFIED` | [test_release_candidate_hardening.py](tests/integration/test_release_candidate_hardening.py) |
| Live hosted Sensifai Logto `RFC 8707`/`CIMD` & live Gatekeeper billing SaaS calls | `BLOCKED` | Blocked on external SaaS credentials (`keycloak` OIDC container verified locally) |
| Embedded 3D canvas (`Rerun`/`Lichtblick`), WebRTC `LiveKit`, NATS/ClickHouse HA, `Rugix` OTA flash | `PLANNED` | Documented roadmap extensions outside `1.0.0-rc.1` runtime |
| ROS 2 Kilted Kaiju (STS) | `NOT SUPPORTED` | Explicitly excluded non-LTS release (`get_distro_profile()` raises `ValueError`) |

## 4. Architecture Overview

```mermaid
flowchart LR
  subgraph Zone1["Zone 1: Control Plane (Cloud or Self-Hosted)"]
    Web["Studio Web Console (React 19 + Vite 6)"]
    MCP["MCP Gateway (mcp==2.3.0 HTTP/STDIO)"]
    API["control_api (FastAPI + Policy + 16-FSM)"]
    PG[("PostgreSQL 17 FORCE RLS")]
    S3[("SeaweedFS S3 Archive")]
    Web --> API
    MCP --> API
    API --> PG
    API --> S3
  end

  subgraph Zone2["Zone 2: Edge Zone (Shared Core)"]
    Edge["edge_gateway (SQLite WAL + mTLS)"]
    ROS2["ROS 2 Worker (Lyrical/Jazzy/Humble)"]
    ROS1["Isolated ROS 1 Container (Noetic Py3.8)"]
    Edge --> ROS2
    Edge --> ROS1
  end

  subgraph Zone3["Zone 3: Physical Hardware Safety (External)"]
    PLC["Safety PLC + Hardwired E-Stop"]
    Act["ros2_control / OEM Servo Loops"]
  end

  Edge == "Outbound TLS 1.3 mTLS /api/v1/edge/sync" ==> API
  ROS2 -- "Bounded Envelope Commands" --> Act
  ROS1 -- "Clamped Twist / Actionlib" --> Act
  PLC -. "Hardware Safety Interlock" .-> Act
```

Deep dive: [docs/architecture/overview.md](docs/architecture/overview.md), [Trust Zones](docs/architecture/trust-zones-and-boundaries.md), [ADRs](docs/architecture/decisions/ADR-001-hybrid-topology.md).

## 5. Core Domain Abstractions

- **`Organization` & `Workspace`:** Legal tenant isolation boundary paired with strict `prod` / `stg` / `sim` environment tags ([docs/concepts/orgs-workspaces-sites-teams.md](docs/concepts/orgs-workspaces-sites-teams.md)).
- **`Site`, `Fleet`, `Team`:** Physical facility grouping, fleet filtering, and operator role assignments (`owner`, `admin`, `reviewer`, `operator`, `auditor`, `viewer`).
- **`CanonicalRobot` & `CapabilityDescriptor`:** Typed hardware/middleware identity requiring live `active_health_ping_ok` and bounded `freshness_ms` before capabilities become `AVAILABLE`.
- **`MissionSpec` & `StepEnvelope`:** Versioned step specification carrying `step_correlation_id`, `fencing_token`, explicit `idempotent` flag, `mux_cmd_topic`, and `clock_source`.
- **`AgentIdentity`:** Non-human AI/MCP principal strictly intersected with delegating user/site/workspace/risk limits.

## 6. Quick Start

### Option A: Self-Hosted Community Stack (Docker Compose + PostgreSQL 17 RLS)

```bash
cd deploy/community
cp .env.example .env
# Edit .env and replace EVERY CHANGE_ME_* value with strong local passwords
docker compose --env-file .env up -d --build
curl -fsS http://127.0.0.1:${ROBOTOPS_API_PORT:-8000}/readyz
```

Open `http://127.0.0.1:${ROBOTOPS_WEB_PORT:-8080}`. Guide: [docs/guides/quickstart-docker-compose.md](docs/guides/quickstart-docker-compose.md).

### Option B: Local Interactive Sandbox (Dev / Testing Only)

```bash
uv sync --all-packages --python 3.13
.venv/bin/robotops serve --host 127.0.0.1 --port 8000 --sandbox-seed
# In a second terminal:
cd web && npm ci && ROBOTOPS_API_PROXY=http://127.0.0.1:8000 npm run dev
```

*(Production mode explicitly forbids `--sandbox-seed`, `use_in_memory_repos=True`, and `allow_insecure_local_dev_tokens=True`.)*

## 7. Installation

Requirements: **Python `3.13` (or `3.14`)**, **`uv` `>=0.13`**, **Node.js `24`**, and optional **Docker** for Compose, PostgreSQL, Keycloak, SeaweedFS, and containerized ROS targets.

```bash
git clone git@github.com:Sensifai-BV/sensios.git
cd sensios
uv sync --all-packages --python 3.13
```

Full developer & runtime instructions: [docs/developer/development-setup.md](docs/developer/development-setup.md).

## 8. Configuration Reference

Control Plane settings load via Pydantic `BaseSettings` with prefix `ROBOTOPS_` ([services/control_api/src/robotops/config.py](services/control_api/src/robotops/config.py)):

- `ROBOTOPS_EDITION` (`"community"` default; `"enterprise"` requires `Sensifai-BV/sensios-enterprise`)
- `ROBOTOPS_ENVIRONMENT` (`"dev" | "test" | "staging" | "production"`)
- `ROBOTOPS_DATABASE_URL` (runtime `robotops_app` `NOSUPERUSER NOBYPASSRLS`) & `ROBOTOPS_DATABASE_ADMIN_URL`
- `ROBOTOPS_STRICT_RUNTIME_ROLE_CHECK` (`true` default)
- `ROBOTOPS_OIDC_ISSUER`, `ROBOTOPS_OIDC_JWKS_URL`, `ROBOTOPS_OIDC_AUDIENCE`, `ROBOTOPS_OIDC_REQUIRED_RESOURCE`
- `ROBOTOPS_TELEMETRY_ENDPOINT`, `ROBOTOPS_TELEMETRY_BUCKET`, `ROBOTOPS_TELEMETRY_SPOOL_DIR`
- Community soft limits: `ROBOTOPS_COMMUNITY_MAX_ORGS=1`, `WORKSPACES=3`, `ROBOTS=25`, `USERS=25`

Complete reference: [docs/reference/configuration-env-reference.md](docs/reference/configuration-env-reference.md).

## 9. End-to-End Operational Workflows

1. **Tenant Onboarding & IAM:** Create Organization -> create `prod`/`stg`/`sim` Workspaces, Sites, Teams -> enforce Last-Owner `409` guard -> manage scoped AI Agent revocation.
2. **Discovery & Truthful Probing:** Register robot + adapter URL -> `POST /probe` verifies active Trigger ping & `freshness_ms` before enabling motion dispatch.
3. **Governed Mission Execution:** Create bounded `MissionSpec` (`Idempotency-Key`) -> policy evaluates bounds & E-stop -> high-risk missions hold in `PENDING_APPROVAL` for single-use SHA-256 human sign-off -> Zone 2 executes bounded step.
4. **Disconnect, Timeout & Reconciliation:** Network partition or ACK drop shifts step to `OUTCOME_UNKNOWN -> RECONCILIATION_REQUIRED`, blocks blind retry, drains Edge SQLite WAL events on reconnect, and requires explicit operator reconciliation before unlocking the robot.

## 10. ROS 1 & ROS 2 Support Matrix

| Distribution | Ubuntu Target | Adapter Package / Image | Support Role | Status |
|---|---|---|---|---|
| **ROS 2 Lyrical Luth (LTS)** | Ubuntu `26.04` (`resolute`) | `robotops-ros2` / `Dockerfile.lyrical` | Primary LTS (`primary_lts`, EOL `2031`) | `VERIFIED` |
| **ROS 2 Jazzy Jalisco (LTS)** | Ubuntu `24.04` (`noble`) | `robotops-ros2` / `Dockerfile.jazzy` | Primary LTS (`primary_lts`, EOL `2029`) | `VERIFIED` |
| **ROS 2 Humble Hawksbill (LTS)** | Ubuntu `22.04` (`jammy`) | `robotops-ros2` / `Dockerfile.humble` | Legacy LTS compat (`secondary_lts_compat`, EOL `2027`) | `IMPLEMENTED` *(profile & Dockerfile)* |
| **ROS 2 Kilted Kaiju (STS)** | Interim | Explicitly rejected | Excluded short-term distro | `NOT SUPPORTED` |
| **ROS 1 Noetic Ninjemys (EOL)** | Ubuntu `20.04` (`Python 3.8`) | `robotops-ros1-bridge` / `Dockerfile.noetic` | Isolated HTTP-bridged container only (`EOL May 2025`) | `VERIFIED` |

Guides: [ROS 2 Adapter Guide](docs/guides/ros2-adapter-guide.md) · [ROS 1 Isolation Guide](docs/guides/ros1-noetic-isolation-guide.md).

## 11. Adapter SDK & Canonical Contracts

- **`packages/contracts/` (`robotops-contracts`):** Pydantic v2 models, 11 JSON Schemas, `MissionFSM.json`, zero-`any` TypeScript contracts (`contracts.ts`), and `robotops_adapter.proto` (`RobotAdapterService`).
- **`sdk/robotops-adapter-sdk/` (`robotops-adapter-sdk`):** `RobotOpsAdapter` ABC, `EnvelopeSafetyGuard`, `HttpAdapterClient` (`trust_env=False`), and `run_adapter_conformance_suite()`.

See [Custom Adapter SDK Guide](docs/guides/custom-adapter-sdk-guide.md) and [Contracts Reference](docs/reference/contracts-schema-reference.md).

## 12. Mission Engine & 16-State FSM

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> PENDING_APPROVAL
    VALIDATING --> APPROVED
    PENDING_APPROVAL --> APPROVED
    PENDING_APPROVAL --> REJECTED
    APPROVED --> CANCELLED
    APPROVED --> QUEUED
    QUEUED --> CANCELLED
    QUEUED --> FAILED
    QUEUED --> OUTCOME_UNKNOWN
    QUEUED --> RUNNING
    RUNNING --> PAUSE_REQUESTED
    PAUSE_REQUESTED --> PAUSED
    PAUSE_REQUESTED --> CANCEL_REQUESTED
    PAUSE_REQUESTED --> OUTCOME_UNKNOWN
    PAUSED --> RUNNING
    PAUSED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    CANCEL_REQUESTED --> FAILED
    CANCEL_REQUESTED --> OUTCOME_UNKNOWN
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> TIMED_OUT
    RUNNING --> OUTCOME_UNKNOWN
    OUTCOME_UNKNOWN --> RECONCILIATION_REQUIRED
    RECONCILIATION_REQUIRED --> SUCCEEDED
    RECONCILIATION_REQUIRED --> FAILED
    RECONCILIATION_REQUIRED --> CANCELLED
```

Non-idempotent and reconciliation-locked transitions cannot auto-retry (`validate_fsm_completeness()`). Details: [Mission FSM & Reconciliation](docs/concepts/mission-fsm-and-reconciliation.md).

## 13. Edge Gateway, Offline WAL & mTLS

`robotops-edge` (`EdgeGatewayAgent` + `EdgeWALStore` + `mtls.py`):
- Crash-safe SQLite storage (`PRAGMA journal_mode = WAL; PRAGMA synchronous = FULL;`).
- Zero inbound factory listening ports; outbound TLS 1.3 minimum (`CERT_REQUIRED`) with ECDSA `spiffe://.../{org}/{site}/{gateway}` client SAN verification.
- Monotonic `fencing_token` lease enforcement (`StaleFencingTokenError`).

Details: [Edge WAL & mTLS](docs/concepts/edge-wal-and-lease-fencing.md).

## 14. Fleet Interop, Telemetry (MCAP) & Simulation

- **Fleet Translators (`robotops-fleet-interop`):** Stateful `VDA5050v3InteropAdapter`, `ISO21423InteropAdapter`, `OpenRMFInteropAdapter` explicitly carrying `safety_certified=False` and `INTEROP_SAFETY_DISCLAIMER`.
- **Telemetry (`robotops-telemetry-worker`):** CRC-validated `.mcap` serialization (`mcap==1.7.0`), bounded `RingBufferSpool`, org-prefixed S3 SigV4 archive (`SeaweedFS` or local POSIX).
- **Simulation (`robotops-sim-runner`):** Deterministic 2D kinematics runner (`run_kinematics_scenario`) + strict `.safetensors` magic-byte guard (`validate_safetensors_artifact`) blocking PyTorch pickle/ZIP payloads.

Guide: [MCAP & Simulation Guide](docs/guides/mcap-telemetry-and-sim-guide.md).

## 15. MCP Gateway & AI Agent Governance

Built on `mcp==2.3.0` (`MCPServer`), supporting stateless Streamable HTTP (`/mcp`) and STDIO (`robotops mcp --transport stdio`):
- 8 governed tools: `list_sites_and_robots`, `get_robot_diagnostics`, `propose_mission`, `get_mission_status`, `cancel_mission`, `trigger_emergency_stop`, `start_sim_validation`, `inspect_audit_chain`.
- `read-only` by default; proposals stop at `PENDING_APPROVAL` with SHA-256 digest; telemetry outputs sanitized via `sanitize_payload_dict()`.

Reference: [MCP Tools & Auth](docs/reference/mcp-tools-reference.md).

## 16. Security & Multi-Tenant Isolation

- PostgreSQL 17 `NOSUPERUSER NOBYPASSRLS` + `FORCE ROW LEVEL SECURITY` scoped by `app.current_org_id` ([isolation.py](services/control_api/src/robotops/iam/isolation.py)).
- OIDC RS256 JWKS verification (`OIDCJWKSVerifier`), optional RFC 8707 resource indicator check.
- Hash-chained `PolicyDecisionLog` ledger verified via `/api/v1/orgs/{org_id}/audit/verify`.
- Automated boundary tests block Enterprise leaks, live `.env` commits, private keys, and binary model weights.

Details: [Threat Model & Controls](docs/security/threat-model-and-controls.md) · [Multi-Tenant Isolation](docs/security/tenant-isolation-model.md).

## 17. Functional Safety Boundaries & Standards Disclaimer

- **Software Does Not Replace Hardware Functional Safety:** SensiOS software, MCP tools, and Edge agents do NOT implement `IEC 61508 SIL 1–4` or `ISO 13849 PLd/PLe` safety functions. Hardwired E-stops and certified Safety PLCs remain mandatory in physical Zone 3.
- **Interoperability != Safety Certification:** `VDA 5050`, `ISO 21423:2026`, and `Open-RMF` integrations coordinate non-safety traffic/orders only.
- **Regulatory Alignment (`EU CRA 2024/2847` & `EU Machinery 2023/1230`):** Supported via SBOMs, coordinated vulnerability disclosure, audit chains, and signed configuration hygiene; statutory conformity remains pending legal/notified-body review ([docs/safety/standards-and-regulatory-posture.md](docs/safety/standards-and-regulatory-posture.md)).

## 18. SensiOS Studio Web Console

`web/` ships a responsive React 19 + Vite 6 + Tailwind v4 SPA built on MIT-clean UI primitives ([AffectPrimitives.tsx](web/src/components/affect/AffectPrimitives.tsx)) and CSS tokens ([tokens.css](web/src/styles/tokens.css)):
- Clear `SIMULATION` / `PRODUCTION` / `STAGING` workspace headers, live freshness metrics, Emergency Stop controls, MCAP frame viewer, simulation/weight validator screens, Org/Team IAM management, Edition/Entitlement quota view, and Audit Hash-Chain inspector.
- Verified with Playwright + `@axe-core/playwright` (`wcag2a`, `wcag2aa`, `wcag21aa`) with Light and Dark themes.

## 19. Community Edition vs. Enterprise Edition

SensiOS Community Core cleanly omits proprietary code while exposing the `robotops.plugins` entry-point SPI consumed by the private **Sensifai-BV/sensios-enterprise** repository (`4-eyes` approval enforcement, `EnterpriseSCIMDirectory`, `Ed25519OfflineLicenseManager` `.lic.jws`, `GatekeeperBillingAdapter`, Enterprise Helm chart & air-gap bundle CLI).

Compare editions & boundaries: [Open-Core Boundary Specification](docs/legal/open-core-boundary.md) · [Surfaces & Editions](docs/product/surfaces-and-editions.md).

## 20. Self-Hosting Overview

Self-host the Community stack with [deploy/community/compose.yaml](deploy/community/compose.yaml) (`postgres:17-alpine`, `chrislusf/seaweedfs`, `quay.io/keycloak/keycloak:26.8.2`, non-root `Dockerfile.control`, Nginx `Dockerfile.web`). Production Enterprise HA Compose & Helm deployments live in `Sensifai-BV/sensios-enterprise`.

Runbook: [Community Self-Hosting Deployment](docs/operations/deployment-community.md).

## 21. Integrations & Prior Sensifai Systems (`AURA`, `DORAI`)

- **`ros2_medkit` (Apache-2.0 SOVD) & `foxglove_bridge` (MIT):** Endpoint descriptor wiring (`IMPLEMENTED`; live daemon integration `EXPERIMENTAL`). See [docs/integrations/ros2-medkit-and-foxglove.md](docs/integrations/ros2-medkit-and-foxglove.md).
- **`VDA 5050 v3.0`, `ISO 21423:2026`, `Open-RMF`:** [docs/integrations/vda5050-iso21423-openrmf.md](docs/integrations/vda5050-iso21423-openrmf.md).
- **`AURA` (`Sensifai-BV/aura`, Proprietary) & `DORAI` (`Sensifai-BV/dorai`, `License: None`):** Audited solely as independent upstream ROS 2 voice/gesture/DOA systems with **zero copied code or ONNX/GGUF weights**. Documented cleanly as interface integration patterns in [AURA Guide](docs/integrations/aura.md) and [DORAI Guide](docs/integrations/dorai.md).

## 22. REST API, CLI & Protobuf Index

- **CLI Entry Points:** `robotops`, `robotops-edge`, `robotops-mcp-stdio`, `robotops-export-contracts` ([docs/reference/cli-reference.md](docs/reference/cli-reference.md)).
- **REST API:** Control & tenant routes under `/api/v1/orgs/{org_id}/...`, `/api/v1/edge/sync`, `/api/v1/meta/edition`, `/healthz`, `/readyz` ([docs/reference/api-reference.md](docs/reference/api-reference.md)).
- **Protobuf / gRPC Contract:** `sensifai.robotops.adapter.v1.RobotAdapterService` ([robotops_adapter.proto](packages/contracts/proto/robotops_adapter.proto)).

## 23. Repository Layout

```text
sensios/
├── packages/contracts/          # robotops-contracts: Pydantic models, 16-FSM, JSON Schemas, TS, Proto
├── sdk/robotops-adapter-sdk/    # robotops-adapter-sdk: RobotOpsAdapter ABC, EnvelopeSafetyGuard, Conformance
├── services/
│   ├── control_api/             # robotops-control: FastAPI/SSE, PG 17 RLS & Alembic, Policy, Mission Engine, MCP
│   ├── edge_gateway/            # robotops-edge: Zone 2 SQLite WAL, SPIFFE TLS 1.3 mTLS, Lease Fence
│   ├── telemetry_worker/        # robotops-telemetry-worker: MCAP read/write, NVMe ring buffer, S3 SigV4 archive
│   └── sim_runner/              # robotops-sim-runner: 2D kinematics simulation & .safetensors weight verifier
├── adapters/
│   ├── ros2/                    # robotops-ros2: Lyrical, Jazzy, Humble worker & diagnostics profile
│   ├── ros1_noetic/             # robotops-ros1-bridge: Isolated ROS 1 Noetic worker (Py 3.8) + host translator
│   └── fleet/                   # robotops-fleet-interop: VDA 5050 v3.0, ISO 21423:2026, Open-RMF adapters
├── web/                         # SensiOS Studio React 19 + Vite 6 + Tailwind v4 SPA + Playwright/axe tests
├── deploy/                      # Community Compose, .env.example, Dockerfiles (control/web), Keycloak, DR scripts
├── sbom/                        # Community CycloneDX SBOMs
├── scripts/                     # Automated CI boundary & Markdown doc link checkers
├── tests/                       # Unit, ASGI/MCP/Edge integration, Docker PG17/Keycloak/ROS/S3 acceptance suites
└── docs/                        # Complete architecture, ADRs, concepts, guides, safety, legal & operations docs
```

## 24. Backward Compatibility & Identifier Migration Plan

While user-facing branding, documentation, and GitHub repositories use **SensiOS** / **`sensios`**, existing Python package names (`robotops*`), CLI binaries (`robotops*`), plugin group (`robotops.plugins`), and `ROBOTOPS_*` environment keys remain preserved in `1.0.0-rc.1` for backward compatibility. See [Technical Identifier Compatibility & Migration Plan](docs/developer/naming-compatibility-and-migration.md).

## 25. Testing & Acceptance Verification

Run locally against the workspace venv and Web Console:

```bash
# Python lint, strict typing, unit & fast integration checks
.venv/bin/ruff check packages sdk services adapters tests scripts
.venv/bin/mypy --strict packages sdk services adapters/ros2/src adapters/ros1_noetic/src adapters/fleet/src tests scripts
.venv/bin/pytest tests/unit tests/integration/test_policy_mission_control_api.py tests/integration/test_mcp_gateway_http_and_stdio.py tests/integration/test_edge_wal_sigkill_and_mtls.py -v

# Boundary & link integrity
python3 scripts/check_boundaries.py
python3 scripts/check_docs.py

# Web production build, vulnerability audit & Playwright + axe-core WCAG E2E suite
cd web && npm run build && npm audit --omit=dev && npm run test:e2e
```

Docker-backed integration tests (`tests/integration/test_pg17_rls_and_keycloak.py`, `test_ros2_and_ros1_adapters.py`, `test_telemetry_fleet_sim.py`, `test_release_candidate_hardening.py`) verify real PostgreSQL 17, Keycloak, SeaweedFS, ROS 2 `Lyrical`/`Jazzy`, isolated ROS 1 `Noetic`, and Gazebo container probes when Docker images are available. See [docs/developer/testing-and-ci.md](docs/developer/testing-and-ci.md).

## 26. Observability & Audit Verification

- Endpoints: `/healthz`, `/readyz`, `/api/v1/orgs/{org_id}/diagnostics`, `/api/v1/orgs/{org_id}/audit`, `/api/v1/orgs/{org_id}/audit/verify`.
- Details: [docs/operations/observability-and-audit.md](docs/operations/observability-and-audit.md).

## 27. Operations, Backup & Restore

- PostgreSQL Alembic migrations: [docs/operations/migrations-and-upgrades.md](docs/operations/migrations-and-upgrades.md).
- Checksummed PG 17 + SeaweedFS + spool backup/restore scripts: [deploy/scripts/backup-stack.sh](deploy/scripts/backup-stack.sh), [deploy/scripts/restore-stack.sh](deploy/scripts/restore-stack.sh), and [docs/operations/backup-and-restore.md](docs/operations/backup-and-restore.md).
- Troubleshooting guide: [docs/operations/troubleshooting.md](docs/operations/troubleshooting.md).

## 28. Release Engineering & CycloneDX SBOMs

Community SBOM artifacts live under `sbom/` alongside supply-chain gates (`pip-audit --local --skip-editable`, `npm audit --omit=dev`, OCI dry-run workflows). See [docs/releases/release-process-and-sboms.md](docs/releases/release-process-and-sboms.md).

## 29. Performance & Scaling Posture

SensiOS `1.0.0-rc.1` is validated for functional correctness, RLS concurrency safety (`FOR UPDATE`), and Edge WAL crash recovery across single-site Compose topologies. Multi-hundred-robot stress benchmarks, ClickHouse telemetry compression rollups, NATS JetStream clusters, and multi-region Kubernetes failover remain **`NOT VERIFIED`** / deferred beyond `1.0.0-rc.1`.

## 30. Known Limitations & Open Blockers

- **Pre-Public Legal/IP Sign-Off (`BLOCKED`):** Repository stays `private` pending counsel sign-off on open-source licensing (`Apache-2.0`), contributor governance (`DCO`/`CLA`), and `psycopg` `LGPL-3.0-only` redistribution review.
- **External SaaS IdP & Gatekeeper Live Calls (`BLOCKED`):** External Logto `RFC 8707`/`CIMD` and live Gatekeeper SaaS charges require non-CI credentials (stubbed/tested cleanly with local Keycloak & HMAC unit/E2E servers).
- **Web Console 3D / WebRTC / OTA Execution (`PLANNED` / `EXPERIMENTAL`):** Embedded 3D `Rerun`/`Lichtblick` viewport, `LiveKit` teleop, and active partition flashing (`Rugix`) are not part of active runtime features in `1.0.0-rc.1`.

## 31. Roadmap

See [docs/product/roadmap-and-scope.md](docs/product/roadmap-and-scope.md) for current scope boundaries and planned post-RC1 enhancements.

## 32. Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and `.github/` pull-request / issue templates. All external PR workflows remain gated while `Sensifai-BV/sensios` is private pending legal sign-off.

## 33. Security Policy & EU CRA Disclosure

Report vulnerabilities privately to **`security@sensifai.com`** per [SECURITY.md](SECURITY.md). Never disclose suspected tenant-isolation or physical-safety flaws in public issues.

## 34. Code of Conduct

Adopted from Sensifai B.V.'s published Contributor Covenant v2.1 policy (`CODE_OF_CONDUCT.md`), subject to final open-source maintainer ratification. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## 35. Licensing, Open-Core Boundaries & Third-Party Notices

- Candidate License: `Apache-2.0` ([LICENSE](LICENSE)) — **pending legal sign-off before public release**.
- Core attribution & repository split notices: [NOTICE](NOTICE) · [docs/legal/open-core-boundary.md](docs/legal/open-core-boundary.md).
- Third-party dependency notices (explicitly documenting `psycopg`/`psycopg-binary` `LGPL-3.0-only` and `certifi` `MPL-2.0`): [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) · [docs/legal/third-party-components.md](docs/legal/third-party-components.md).

## 36. Support

See [SUPPORT.md](SUPPORT.md) and https://sensifai.com/en/contact.

## 37. Changelog

See [CHANGELOG.md](CHANGELOG.md) and [docs/releases/1.0.0-rc.1.md](docs/releases/1.0.0-rc.1.md).

## 38. Documentation Hub & Attribution

**SensiOS** is developed by **Sensifai B.V.** (*One Platform. Every Robot.*). Navigate the complete technical documentation index at [docs/README.md](docs/README.md).
