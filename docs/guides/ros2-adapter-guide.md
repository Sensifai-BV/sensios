# ROS 2 Adapter Guide (`Lyrical`, `Jazzy`, `Humble`)

- **Package:** `robotops-ros2` ([adapters/ros2/](../../adapters/ros2/))
- **Supported Distributions:**
  - `ros2_lyrical` (Ubuntu `26.04-resolute`, Python `3.12+`, `primary_lts`, EOL `2031`)
  - `ros2_jazzy` (Ubuntu `24.04-noble`, Python `3.12`, `primary_lts`, EOL `2029`)
  - `ros2_humble` (Ubuntu `22.04-jammy`, Python `3.10`, `secondary_lts_compat`, EOL `2027`)
- **Excluded:** Short-term release **ROS 2 Kilted Kaiju** is explicitly **`NOT SUPPORTED`** (`get_distro_profile()` raises `ValueError`).

## Architecture & Topics Bridged (`worker_ros2.py`)

`RobotOpsROS2WorkerNode` subscribes/calls real `rclpy` interfaces inside the distribution container:
- Publishers: `Twist` on `ROBOTOPS_MUX_CMD_TOPIC` (default `/kb_teleop/cmd_vel`)
- Subscriptions: `std_msgs/msg/String` telemetry on `ROBOTOPS_TELEMETRY_TOPIC` (`/robotops/telemetry`) and `rosgraph_msgs/msg/Clock` on `/clock` (`use_sim_time`)
- Clients (`std_srvs/srv/Trigger`): `/robotops/health_ping`, `/robotops/execute_step`, `/robotops/cancel_step`
- Domain Safety Check: `is_linux_safe_domain_id(domain_id)` flags `ROS_DOMAIN_ID` values outside `0..101`

## Build & Run Containerized ROS 2 Worker

```bash
# Example: ROS 2 Lyrical
docker build -f adapters/ros2/Dockerfile.lyrical -t sensios-ros2:lyrical .
docker run --rm -p 127.0.0.1:19220:19220 \
  -e ROS_DOMAIN_ID=42 \
  -e ROBOTOPS_USE_SIM_TIME=1 \
  sensios-ros2:lyrical
```

See `tests/integration/test_ros2_and_ros1_adapters.py` for automated `ros:lyrical-ros-base` and `ros:jazzy-ros-base` container integration verification.
