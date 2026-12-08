# Isolated ROS 1 Noetic Compatibility Guide

ROS 1 Noetic Ninjemys reached upstream EOL on **May 31, 2025** on Ubuntu 20.04 / Python 3.8. SensiOS isolates `rospy` completely inside container images so legacy ROS 1 fleets never pollute the Python 3.13+ Control Plane or Zone 2 Edge Gateway ([ADR-002](../architecture/decisions/ADR-002-ros1-isolation.md)).

## Two-Part Architecture

1. **In-Container ROS 1 Worker ([worker_ros1.py](../../adapters/ros1_noetic/worker_ros1.py)):** Runs under Python 3.8 inside `ros:noetic-ros-base` ([Dockerfile.noetic](../../adapters/ros1_noetic/Dockerfile.noetic)), initializing `rospy` node `robotops_ros1_bridge` and bridging HTTP JSON endpoints onto `/robotops/health_ping`, `/robotops/execute_step`, `/robotops/cancel_step`, `/robotops/telemetry`, `/clock`, and `mux_cmd_topic`.
2. **Host-Side Translator (`robotops-ros1-bridge`, [translator.py](../../adapters/ros1_noetic/src/robotops_ros1_bridge/translator.py)):**
   - `map_ros1_actionlib_state()`: Maps `actionlib_msgs/GoalStatus` (`0..9`) cleanly to 16-state `MissionState` (converting `9 LOST` -> `OUTCOME_UNKNOWN`).
   - `translate_ros1_odom_to_pose()`: Converts `nav_msgs/Odometry` quaternion pose into finite planar `[x, y, yaw_rad]`.
   - `translate_canonical_twist_to_ros1()`: Clamps speeds to `OperationalEnvelope` bounds cleanly.

## Run Isolated Container

```bash
docker build -f adapters/ros1_noetic/Dockerfile.noetic -t sensios-ros1:noetic .
docker run --rm -p 127.0.0.1:19111:19111 -e ROS_MASTER_URI=http://127.0.0.1:11311 sensios-ros1:noetic
```

Verify from host: `.venv/bin/robotops conformance --adapter-url http://127.0.0.1:19111 --robot-id rob-noetic-1`.
