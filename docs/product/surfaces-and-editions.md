# Surfaces & Editions Matrix

SensiOS organizes capabilities across six named product surfaces unified into **two Git repositories** (`Sensifai-BV/sensios` and `Sensifai-BV/sensios-enterprise`), rather than fragmented micro-repositories.

| Surface | Operational Responsibility | Where It Lives in Code | Current Status |
|---|---|---|---|
| **SensiOS Community** | Open-source candidate (`Apache-2.0` pending legal sign-off) single-node/Compose core with quota-bounded Community controls (`1` org, `3` workspaces, `25` robots, `25` users by default — safety actions never quota-blocked) | `Sensifai-BV/sensios` (`services/control_api`, `web/`, `deploy/community/`) | **`VERIFIED`** (`1.0.0-rc.1`, kept `private` pending legal review) |
| **SensiOS Enterprise** | Commercial self-hosted/air-gapped extensions via `robotops.plugins` SPI: 4-eyes approval (`Approver != Creator`), `EnterpriseSCIMDirectory` payload/role mapper, Ed25519 `.lic.jws` offline license verification, Gatekeeper HMAC webhook/outbox, Helm chart | `Sensifai-BV/sensios-enterprise` (`enterprise/`, `deploy/enterprise/`) | **`VERIFIED`** (SPI, Compose config, Helm render, PG 17 E2E; live cloud Gatekeeper API **`BLOCKED`** without external creds) |
| **SensiOS Edge** | Zone 2 outbound-only TLS 1.3 `spiffe://` mTLS agent, crash-safe SQLite WAL outbox (`synchronous=FULL`), lease fencing, local `EnvelopeSafetyGuard`, shared identically across Community & Enterprise | `services/edge_gateway/` (`robotops-edge`) | **`VERIFIED`** (`test_edge_wal_sigkill_and_mtls.py` & RC hardening suite) |
| **SensiOS Fleet** | `VDA 5050 v3.0.0`, `ISO 21423:2026`, and `Open-RMF` order/task/place translation adapters + fleet registry grouping & filtering | `adapters/fleet/` (`robotops-fleet-interop`) & Control API UI | **`VERIFIED`** (schema/adapter conformance; live physical vendor hardware fleet dispatch **`NOT VERIFIED`**) |
| **SensiOS Missions** | 16-state durable FSM (`MissionState`), SHA-256 single-use approvals, `FOR UPDATE` PostgreSQL leasing, policy engine, `OUTCOME_UNKNOWN` manual reconciliation, hash-chained `PolicyDecisionLog` | `packages/contracts/` + `services/control_api/src/robotops/{missions,policy}/` | **`VERIFIED`** (`test_contracts_fsm.py`, `test_policy_mission_control_api.py`, `test_release_candidate_hardening.py`) |
| **SensiOS Studio** | Browser operations & admin SPA (`React 19 + Vite 6 + Tailwind v4`, `AffectPrimitives`, dark/light operator modes, MCAP frame viewer, sim runner UI, `.safetensors` check UI, audit chain verifier) | `web/` | **`VERIFIED`** (Vite build, Playwright + `axe-core` acceptance suite) |

## Community vs. Enterprise Edition Feature Summary

| Feature / Boundary | Community (`sensios`) | Enterprise (`sensios-enterprise`) | Implementation Guarantee |
|---|---:|---:|---|
| Core Mission 16-FSM, Reconciliation, Edge WAL, ROS 2/1, MCP, MCAP | Yes | Yes | Identical Community Core code across both editions |
| Multi-Org creation (beyond default `1` org limit) | Soft quota (`402` above limit) | Configurable / Unbounded | `CommunityQuotaEvaluator` |
| Emergency Stop (`robot.estop`), `mission.cancel`, `mission.reconcile`, `audit.read` | **Never Gated** | **Never Gated** | `SAFETY_EXEMPT_ACTIONS` |
| 4-Eyes Separation (`Approver != Requester` on high-risk/destructive missions) | Optional (`CommunityDefaultApprovalPolicy`) | **Enforced (`FourEyesApprovalPolicy`)** | Verified via `robotops.plugins` |
| SCIM 2.0 User/Group Sync Endpoint | `403 EDITION_REQUIRED` | Enabled (`EnterpriseSCIMDirectory`) | Verified in API + unit tests |
| Ed25519 Offline License (`.lic.jws`) | `403 EDITION_REQUIRED` | Enabled (`Ed25519OfflineLicenseManager`) | Challenge + signed JWS + `installation_id` |
| Gatekeeper Billing Webhook & Usage Outbox | `403 EDITION_REQUIRED` | Enabled (`GatekeeperBillingAdapter`) | Safe `readonly_non_safety` preserves E-Stop |
| Helm Chart & Air-Gap Bundle Manifest CLI | Community Compose only | `deploy/enterprise/helm/`, `robotops-enterprise` CLI | Helm `3.17.3` template verified |
