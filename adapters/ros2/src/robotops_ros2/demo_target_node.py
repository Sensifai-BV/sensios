"""Real ROS 2 target robot node for DDS verification & SIGKILL ghost-topic tests."""

from __future__ import annotations

import json
import os
import time

import rclpy
from builtin_interfaces.msg import Time
from geometry_msgs.msg import Twist
from rclpy.node import Node
from rosgraph_msgs.msg import Clock
from std_msgs.msg import String
from std_srvs.srv import Trigger


class DemoROS2RobotNode(Node):
    """Publishes telemetry + /clock, subscribes to mux cmd_vel, serves Trigger RPCs."""

    def __init__(self) -> None:
        super().__init__("demo_ros2_robot")
        self.mux_topic = os.environ.get("ROBOTOPS_MUX_CMD_TOPIC", "/kb_teleop/cmd_vel")
        self.pose = [0.0, 0.0, 0.0]
        self.sim_step = 0
        self.last_twist = (0.0, 0.0)
        self.step_delay_s = float(os.environ.get("ROBOTOPS_DEMO_STEP_DELAY_S", "0.05"))

        self.telem_pub = self.create_publisher(String, "/robotops/telemetry", 10)
        self.clock_pub = self.create_publisher(Clock, "/clock", 10)
        self.create_subscription(Twist, self.mux_topic, self._on_cmd, 10)

        self.create_service(Trigger, "/robotops/health_ping", self._on_health)
        self.create_service(Trigger, "/robotops/execute_step", self._on_execute)
        self.create_service(Trigger, "/robotops/cancel_step", self._on_cancel)
        self.create_timer(0.1, self._on_timer)

    def _on_cmd(self, msg: Twist) -> None:
        self.last_twist = (float(msg.linear.x), float(msg.angular.z))
        self.pose[0] += float(msg.linear.x) * 0.25
        self.pose[2] += float(msg.angular.z) * 0.1

    def _on_timer(self) -> None:
        self.sim_step += 1
        clk = Clock()
        clk.clock = Time(sec=self.sim_step // 10, nanosec=(self.sim_step % 10) * 100_000_000)
        self.clock_pub.publish(clk)
        msg = String()
        msg.data = json.dumps(
            {"pose": self.pose, "estop_asserted": "false", "twist": list(self.last_twist)}
        )
        self.telem_pub.publish(msg)

    def _on_health(self, _req: Trigger.Request, resp: Trigger.Response) -> Trigger.Response:
        resp.success = True
        resp.message = f"healthy pose={self.pose}"
        return resp

    def _on_execute(self, _req: Trigger.Request, resp: Trigger.Response) -> Trigger.Response:
        time.sleep(self.step_delay_s)
        self.pose[0] += 0.5
        resp.success = True
        resp.message = f"reached pose={self.pose}"
        return resp

    def _on_cancel(self, _req: Trigger.Request, resp: Trigger.Response) -> Trigger.Response:
        self.last_twist = (0.0, 0.0)
        resp.success = True
        resp.message = "step stopped cleanly"
        return resp


def main() -> None:
    rclpy.init()
    node = DemoROS2RobotNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
