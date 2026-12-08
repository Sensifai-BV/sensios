<p align="center">
  <img src="assets/sensios-banner.png" alt="SensiOS by Sensifai — One Platform. Every Robot." width="100%" />
</p>

<p align="center">
  <img src="assets/sensios-logo.png" alt="SensiOS Logo" width="64" />
</p>

# SensiOS Documentation Hub

**Product:** SensiOS — *by Sensifai* · **Tagline:** *One Platform. Every Robot.*
**Category:** Robotics Operations Platform · **Baseline Version:** `1.0.0-rc.1` (`1.0.0rc1`)

## Status Vocabulary

Every capability, surface, and integration documented in `Sensifai-BV/sensios` uses strictly one of these evidence-backed statuses:

| Status | Meaning |
|---|---|
| `VERIFIED` | Exercised by automated tests or executable validation observed in source/CI against real runtime or container targets |
| `IMPLEMENTED` | Coded and wired into runtime APIs/packages, verified by unit/contract tests or inspected behavior |
| `EXPERIMENTAL` | Prototype, partial adapter/bridge, or local-only integration not hardened for unattended production |
| `PLANNED` | Designed and scoped in architecture specifications, not yet implemented in code |
| `BLOCKED` | Stopped on an external dependency, missing third-party credentials, or formal legal/business sign-off |
| `NOT SUPPORTED` | Explicitly excluded from support scope (for example ROS 2 Kilted Kaiju STS) |

---

## Documentation Index

### Product & Overview
- [Product Overview](product/overview.md)
- [Surfaces & Editions Matrix](product/surfaces-and-editions.md)
- [Roadmap & Explicitly Excluded Scope](product/roadmap-and-scope.md)

### Architecture & ADRs
- [Architecture Overview](architecture/overview.md)
- [Three Trust Zones & Hardware Safety Boundary](architecture/trust-zones-and-boundaries.md)
- [Control Plane & Zone 2 Edge Runtime](architecture/control-plane-and-edge.md)
- [Enterprise Plugin SPI (`robotops.plugins`)](architecture/enterprise-plugin-spi.md)
- [ADR-001: Hybrid Edge-Autonomous Topology](architecture/decisions/ADR-001-hybrid-topology.md)
- [ADR-002: Isolated ROS 1 Noetic Compatibility](architecture/decisions/ADR-002-ros1-isolation.md)
- [ADR-003: Canonical Contracts & Adapter RPC](architecture/decisions/ADR-003-canonical-contracts.md)
- [ADR-004: Unified Core Stack](architecture/decisions/ADR-004-unified-core-stack.md)
- [ADR-005: Open-Core Boundary & Billing SPI](architecture/decisions/ADR-005-open-core-and-billing-spi.md)

### Core Concepts
- [Organizations, Workspaces, Sites & Teams](concepts/orgs-workspaces-sites-teams.md)
- [Capabilities vs. Raw Topics (Truthful Readiness)](concepts/capabilities-vs-topics.md)
- [16-State Mission FSM & `OUTCOME_UNKNOWN` Reconciliation](concepts/mission-fsm-and-reconciliation.md)
- [Edge SQLite WAL, SPIFFE mTLS & Lease Fencing](concepts/edge-wal-and-lease-fencing.md)
- [MCP Gateway & AI Agent Governance](concepts/mcp-and-agent-governance.md)

### User & Developer Guides
- [Quickstart with Docker Compose](guides/quickstart-docker-compose.md)
- [Local Dev Sandbox Quickstart](guides/local-sandbox-quickstart.md)
- [ROS 2 Adapter Guide (Lyrical, Jazzy, Humble)](guides/ros2-adapter-guide.md)
- [Isolated ROS 1 Noetic Compatibility Guide](guides/ros1-noetic-isolation-guide.md)
- [MCP Integration Guide (Streamable HTTP & STDIO)](guides/mcp-integration-guide.md)
- [MCAP Telemetry, S3 & Simulation Guide](guides/mcap-telemetry-and-sim-guide.md)
- [Custom Adapter SDK Guide](guides/custom-adapter-sdk-guide.md)

### Developer Reference & Migration
- [Development Setup](developer/development-setup.md)
- [Testing & CI Matrix](developer/testing-and-ci.md)
- [Contracts & Schema Codegen](developer/contracts-and-codegen.md)
- [Technical Identifier Compatibility & Migration Plan](developer/naming-compatibility-and-migration.md)

### Reference Specifications
- [CLI Reference (`robotops`, `robotops-edge`)](reference/cli-reference.md)
- [REST / OpenAPI Route Reference](reference/api-reference.md)
- [MCP Tools & Auth Reference](reference/mcp-tools-reference.md)
- [Environment Configuration Reference (`ROBOTOPS_*`)](reference/configuration-env-reference.md)
- [Canonical Contracts Schema Reference](reference/contracts-schema-reference.md)

### Operations & Runbooks
- [Community Self-Hosting Deployment](operations/deployment-community.md)
- [PostgreSQL Migrations & Upgrades](operations/migrations-and-upgrades.md)
- [Backup & Restore Runbook](operations/backup-and-restore.md)
- [Troubleshooting Guide](operations/troubleshooting.md)
- [Observability & Audit Hash-Chain Verification](operations/observability-and-audit.md)

### Integrations & Ecosystem
- [`ros2_medkit` (SOVD) & `foxglove_bridge`](integrations/ros2-medkit-and-foxglove.md)
- [`VDA 5050 v3.0`, `ISO 21423:2026` & `Open-RMF`](integrations/vda5050-iso21423-openrmf.md)
- [AURA Multi-Modal Integration Guide](integrations/aura.md)
- [DORAI Voice Front-End Integration Guide](integrations/dorai.md)

### Security, Safety & Legal Governance
- [Threat Model & Security Controls](security/threat-model-and-controls.md)
- [Multi-Tenant Isolation Model](security/tenant-isolation-model.md)
- [OIDC, mTLS PKI & Key Hygiene](security/oidc-mtls-and-key-hygiene.md)
- [Functional Safety Boundaries](safety/functional-safety-boundary.md)
- [Operational Envelopes & Emergency Stop](safety/operational-envelopes-and-estop.md)
- [Standards & Regulatory Posture](safety/standards-and-regulatory-posture.md)
- [Licensing Matrix & Legal Review Gate](legal/licensing-matrix.md)
- [Open-Core Boundary Specification](legal/open-core-boundary.md)
- [Third-Party Components Inventory](legal/third-party-components.md)

### Releases
- [Release Notes: `1.0.0-rc.1`](releases/1.0.0-rc.1.md)
- [Release Engineering & CycloneDX SBOMs](releases/release-process-and-sboms.md)
- [Pre-Public Open-Source Readiness Checklist](releases/open-source-readiness-checklist.md)
