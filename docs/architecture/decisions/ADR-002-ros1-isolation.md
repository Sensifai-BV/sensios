# ADR-002: Isolated ROS 1 Noetic Compatibility Container

- **Status:** `VERIFIED` / Active Baseline (`1.0.0-rc.1`)
- **Context:** ROS 1 Noetic Ninjemys reached EOL on May 31, 2025, locked to Ubuntu 20.04 and Python 3.8. Control Plane, Edge Gateway, and MCP SDK (`2.3.0`) run on Python 3.13/3.14. Native `ros1_bridge` packages do not ship for Ubuntu 24.04/26.04.
- **Decision:** Never install or import `rospy` into Control Plane, Edge Gateway, or MCP environments. Run `worker_ros1.py` exclusively inside isolated `osrf/ros:noetic` / `ros:noetic-ros-base` containers (`adapters/ros1_noetic/Dockerfile.noetic`) bridged via versioned HTTP/JSON (`/v1/health`, `/v1/steps/execute`, `/v1/steps/{id}`, `/v1/steps/{id}/cancel`) and host-side `robotops-ros1-bridge` translators.
- **Consequences:** Zero Python ABI/OpenSSL cross-contamination (`test_host_runtime_free_of_rospy_and_validates_distro_profiles`), isolated legacy container lifecycle, clean removal path when customers retire Noetic hardware.
