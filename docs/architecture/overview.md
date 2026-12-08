# SensiOS Architecture Overview

SensiOS uses a modular **Hybrid Edge-Autonomous** architecture organized into three physical & trust zones across a unified Python 3.13 / PostgreSQL 17 / React 19 stack.

```mermaid
flowchart TB
  subgraph Z1["Zone 1: Control & Management Plane (Cloud or Self-Hosted)"]
    API["control_api (FastAPI + Policy + 16-FSM Mission Engine)"]
    MCP["MCP Gateway (mcp==2.3.0 Streamable HTTP / STDIO)"]
    PG[("PostgreSQL 17 (NOBYPASSRLS + FORCE RLS)")]
    S3[("SeaweedFS / POSIX S3 (orgs/{org_id}/...)")]
    UI["SensiOS Studio Web Console (React 19 + Vite 6 + Tailwind v4)"]
    UI --> API
    MCP --> API
    API --> PG
    API --> S3
  end

  subgraph Z2["Zone 2: Edge Operations Zone (Shared Core Across Community & Enterprise)"]
    EDGE["edge_gateway (EdgeWALStore SQLite FULL + spiffe:// mTLS)"]
    ROS2["ROS 2 Adapter (Lyrical / Jazzy / Humble)"]
    ROS1["Isolated ROS 1 Noetic Container (Py 3.8 HTTP/JSON Bridge)"]
    FLT["Fleet Interop (VDA 5050 v3.0 / ISO 21423 / Open-RMF)"]
    EDGE -->|"EnvelopeSafetyGuard"| ROS2
    EDGE -->|"Versioned HTTP+JSON / Proto Contract"| ROS1
    EDGE --> FLT
  end

  subgraph Z3["Zone 3: Hardware & Certified Functional Safety (External to SensiOS)"]
    PLC["Safety PLC (ISO 13849 PLd / IEC 61508 SIL 2+) & Hardwired E-Stop"]
    RT["ros2_control / OEM Motion Controller (PREEMPT_RT)"]
  end

  EDGE == "Boundary 1: Outbound-Only TLS 1.3 mTLS (/api/v1/edge/sync)" ==> API
  ROS2 -- "Boundary 2: Bounded Supervisory Commands Only" --> RT
  ROS1 -- "Boundary 2: Clamped Twist / move_base Action" --> RT
  PLC -. "Physical Interlock Underneath Software" .-> RT
```

## Architectural Principles Verified in Source

1. **Single Shared Zone 2 Edge Core (`robotops-edge`):** Both Community and Enterprise run the exact same Zone 2 Edge SQLite WAL & `EnvelopeSafetyGuard` safety logic ([services/edge_gateway/](../../services/edge_gateway/)).
2. **ABI Isolation for EOL ROS 1:** `robotops_ros1_bridge` runs ROS 1 `rospy` solely inside `ros:noetic-ros-base` (`Ubuntu 20.04` / `Python 3.8`), communicating with Control/Edge solely over bounded JSON/HTTP ([adapters/ros1_noetic/](../../adapters/ros1_noetic/)). Test suite asserts `importlib.util.find_spec("rospy") is None` on the Control host.
3. **Hexagonal Ports & Enterprise SPI (`robotops.plugins`):** [services/control_api/src/robotops/ports/interfaces.py](../../services/control_api/src/robotops/ports/interfaces.py) decouples PostgreSQL RLS repositories, adapter transports, billing, and offline licensing from proprietary Enterprise code. See [Enterprise Plugin SPI](enterprise-plugin-spi.md).
4. **In-Memory Repos Strictly Dev/Test-Only:** `_build_default_container()` in [app.py](../../services/control_api/src/robotops/api/app.py) raises `RuntimeError` if `ROBOTOPS_USE_IN_MEMORY_REPOS=true` or `ROBOTOPS_ALLOW_INSECURE_LOCAL_DEV_TOKENS=true` under `ROBOTOPS_ENVIRONMENT=production`.

Next: [Three Trust Zones & Boundaries](trust-zones-and-boundaries.md) · [Control Plane & Edge](control-plane-and-edge.md)
