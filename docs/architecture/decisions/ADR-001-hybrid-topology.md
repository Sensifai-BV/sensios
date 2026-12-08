# ADR-001: Hybrid Edge-Autonomous Topology

- **Status:** `VERIFIED` / Active Baseline (`1.0.0-rc.1`)
- **Context:** Pure cloud control breaks during factory WAN dropouts and requires hazardous inbound firewall ports; pure LAN scripts lack centralized multi-org RBAC, audit logging, and fleet visibility.
- **Decision:** Adopt a **Hybrid Edge-Autonomous** architecture (`Zone 1` Control Plane + `Zone 2` autonomous Edge Gateway communicating over outbound-only TLS 1.3 mTLS `/api/v1/edge/sync`).
- **Consequences:** Active bounded missions finish cleanly under Edge `EdgeWALStore` control across WAN disconnects without unsafe mid-motion stalls or unauthenticated inbound factory ports. Single shared Zone 2 Python core (`robotops-edge`) runs identically in both Community and Enterprise.
