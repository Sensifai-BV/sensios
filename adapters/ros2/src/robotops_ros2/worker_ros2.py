"""Standalone in-container ROS 2 HTTP/JSON worker using rclpy (Lyrical/Jazzy/Humble)."""

from __future__ import annotations

import json
import math
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rosgraph_msgs.msg import Clock
from std_msgs.msg import String
from std_srvs.srv import Trigger


class RobotOpsROS2WorkerNode(Node):
    """Bridges RobotOps canonical JSON RPCs onto real rclpy services, /clock & mux topics."""

    def __init__(self) -> None:
        use_sim_time = os.environ.get("ROBOTOPS_USE_SIM_TIME", "0") == "1"
        super().__init__(
            "robotops_ros2_adapter",
            parameter_overrides=[
                Parameter("use_sim_time", Parameter.Type.BOOL, use_sim_time)
            ],
        )
        self.adapter_id = os.environ.get("ROBOTOPS_ADAPTER_ID", "adp-ros2-worker")
        self.adapter_version = "1.0.0"
        self.distro = os.environ.get("ROBOTOPS_ROS_DISTRO", "lyrical")
        self.middleware = f"ros2_{self.distro}"
        self.robot_id = os.environ.get("ROBOTOPS_ROBOT_ID", "rob-ros2-01")
        self.domain_id = int(os.environ.get("ROS_DOMAIN_ID", "42"))
        self.mux_cmd_topic = os.environ.get(
            "ROBOTOPS_MUX_CMD_TOPIC", "/kb_teleop/cmd_vel"
        )
        self.health_service = os.environ.get(
            "ROBOTOPS_HEALTH_SERVICE", "/robotops/health_ping"
        )
        self.step_service = os.environ.get(
            "ROBOTOPS_STEP_SERVICE", "/robotops/execute_step"
        )
        self.cancel_service = os.environ.get(
            "ROBOTOPS_CANCEL_SERVICE", "/robotops/cancel_step"
        )
        self.telemetry_topic = os.environ.get(
            "ROBOTOPS_TELEMETRY_TOPIC", "/robotops/telemetry"
        )

        self.lock = threading.Lock()
        self.last_telemetry_mono: float | None = None
        self.last_pose: list[float] = [0.0, 0.0, 0.0]
        self.estop_asserted: str = "false"
        self.clock_ns: int | None = None
        self.max_fencing_token: int = 0
        self.active_correlation_id: str | None = None
        self.steps: dict[str, dict[str, Any]] = {}

        self.cmd_pub = self.create_publisher(Twist, self.mux_cmd_topic, 10)
        self.create_subscription(String, self.telemetry_topic, self._on_telemetry, 10)
        self.create_subscription(Clock, "/clock", self._on_clock, 10)

        self.health_cli = self.create_client(Trigger, self.health_service)
        self.step_cli = self.create_client(Trigger, self.step_service)
        self.cancel_cli = self.create_client(Trigger, self.cancel_service)

    def _on_telemetry(self, msg: String) -> None:
        with self.lock:
            self.last_telemetry_mono = time.monotonic()
            try:
                data = json.loads(msg.data)
                if isinstance(data.get("pose"), list) and len(data["pose"]) >= 3:
                    self.last_pose = [float(x) for x in data["pose"][:3]]
                if "estop_asserted" in data:
                    self.estop_asserted = str(data["estop_asserted"]).lower()
            except ValueError:
                pass

    def _on_clock(self, msg: Clock) -> None:
        with self.lock:
            self.clock_ns = int(msg.clock.sec) * 1_000_000_000 + int(msg.clock.nanosec)

    def _call_trigger_sync(self, client: Any, timeout_s: float = 1.5) -> tuple[bool, str]:
        if not client.wait_for_service(timeout_sec=min(0.5, timeout_s)):
            return False, "service unavailable"
        done_ev = threading.Event()
        holder: dict[str, Any] = {}
        future = client.call_async(Trigger.Request())

        def _done(fut: Any) -> None:
            try:
                holder["resp"] = fut.result()
            except Exception as exc:
                holder["err"] = str(exc)
            done_ev.set()

        future.add_done_callback(_done)
        if not done_ev.wait(timeout=timeout_s):
            return False, "service RPC timed out"
        if "err" in holder:
            return False, str(holder["err"])
        resp = holder.get("resp")
        if resp is None:
            return False, "empty trigger response"
        return bool(resp.success), str(resp.message)

    def probe_health(self) -> dict[str, Any]:
        ping_ok, _msg = self._call_trigger_sync(self.health_cli, timeout_s=1.2)
        with self.lock:
            if self.last_telemetry_mono is None:
                freshness_ms = 999999
            else:
                freshness_ms = max(
                    0, int((time.monotonic() - self.last_telemetry_mono) * 1000)
                )
            pose = list(self.last_pose)
            estop = self.estop_asserted
            active_corr = self.active_correlation_id
        return {
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "middleware": self.middleware,
            "ros_ok": ping_ok,
            "active_health_ping_ok": ping_ok,
            "freshness_ms": freshness_ms,
            "estop_asserted": estop,
            "pose": pose,
            "active_correlation_id": active_corr,
            "capabilities": [
                "nav.navigate_to_pose@1.0.0",
                "base.stop@1.0.0",
                "diagnostics.inspect@1.0.0",
            ],
        }

    def execute_step(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        env = payload.get("envelope", {})
        corr = str(env.get("step_correlation_id", ""))
        token = int(env.get("fencing_token", 0))
        params = env.get("params") or {}
        if not corr:
            return 400, {"detail": "missing step_correlation_id"}

        with self.lock:
            if corr in self.steps:
                return 200, dict(self.steps[corr])
            if token < self.max_fencing_token:
                return 409, {
                    "detail": (
                        f"stale fencing_token {token} < {self.max_fencing_token}"
                    )
                }
            self.max_fencing_token = token
            self.active_correlation_id = corr
            rec = {
                "step_correlation_id": corr,
                "state": "RUNNING",
                "message": "dispatched to ROS 2 target",
                "pose": list(self.last_pose),
                "postcondition_met": None,
                "evidence": {
                    "mux_cmd_topic": self.mux_cmd_topic,
                    "ros_clock_ns": self.clock_ns,
                },
            }
            self.steps[corr] = rec

        if env.get("mux_cmd_topic") and params.get("cmd_topic") == "/cmd_vel":
            with self.lock:
                self.steps[corr]["state"] = "FAILED"
                self.steps[corr]["message"] = "blocked raw /cmd_vel mux bypass"
                self.active_correlation_id = None
            return 200, dict(self.steps[corr])

        # Publish bounded velocity kick on safe mux topic when requested
        twist = Twist()
        lin = float(params.get("linear_mps", 0.2))
        ang = float(params.get("angular_rps", 0.0))
        if not (math.isfinite(lin) and math.isfinite(ang)):
            with self.lock:
                self.steps[corr]["state"] = "FAILED"
                self.steps[corr]["message"] = "non-finite velocity rejected"
                self.active_correlation_id = None
            return 200, dict(self.steps[corr])
        twist.linear.x = max(-1.5, min(1.5, lin))
        twist.angular.z = max(-2.0, min(2.0, ang))
        self.cmd_pub.publish(twist)

        ok, msg = self._call_trigger_sync(
            self.step_cli, timeout_s=min(4.0, float(env.get("timeout_s", 5.0)))
        )
        # Send zero Twist after step completes/cancels & await fresh DDS telemetry sample
        self.cmd_pub.publish(Twist())
        after_rpc = time.monotonic()
        deadline = after_rpc + 0.35
        while time.monotonic() < deadline:
            with self.lock:
                if self.last_telemetry_mono is not None and self.last_telemetry_mono > after_rpc:
                    break
            time.sleep(0.02)

        with self.lock:
            current_state = self.steps[corr]["state"]
            if current_state in {"CANCELLED", "CANCEL_REQUESTED"}:
                final_state = "CANCELLED"
                postcond = False
            elif ok:
                final_state = "SUCCEEDED"
                postcond = True
            else:
                final_state = "OUTCOME_UNKNOWN" if "timed out" in msg else "FAILED"
                postcond = False
            self.steps[corr] = {
                "step_correlation_id": corr,
                "state": final_state,
                "message": msg,
                "pose": list(self.last_pose),
                "postcondition_met": postcond,
                "evidence": {
                    "mux_cmd_topic": self.mux_cmd_topic,
                    "ros_clock_ns": self.clock_ns,
                    "ros_domain_id": self.domain_id,
                },
            }
            if self.active_correlation_id == corr:
                self.active_correlation_id = None
            return 200, dict(self.steps[corr])

    def get_step_status(self, corr: str) -> tuple[int, dict[str, Any]]:
        with self.lock:
            if corr not in self.steps:
                return 404, {"detail": f"unknown step_correlation_id={corr}"}
            return 200, dict(self.steps[corr])

    def cancel_step(self, corr: str, reason: str) -> tuple[int, dict[str, Any]]:
        with self.lock:
            rec = self.steps.get(corr)
            if rec is None:
                return 404, {"detail": f"unknown step_correlation_id={corr}"}
            if rec["state"] in {"SUCCEEDED", "FAILED", "CANCELLED"}:
                return 200, {
                    "step_correlation_id": corr,
                    "cancelled": False,
                    "terminal_state": rec["state"],
                    "message": f"already terminal ({rec['state']}): {reason}",
                }
            rec["state"] = "CANCELLED"
            rec["message"] = f"cancelled: {reason}"
            rec["postcondition_met"] = False
            if self.active_correlation_id == corr:
                self.active_correlation_id = None
        self.cmd_pub.publish(Twist())
        self._call_trigger_sync(self.cancel_cli, timeout_s=1.0)
        return 200, {
            "step_correlation_id": corr,
            "cancelled": True,
            "terminal_state": "CANCELLED",
            "message": reason,
        }


def serve_worker(host: str = "127.0.0.1", port: int = 19220) -> None:
    rclpy.init()
    node = RobotOpsROS2WorkerNode()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    spin_thread = threading.Thread(target=executor.spin, daemon=True)
    spin_thread.start()

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, body: dict[str, Any]) -> None:
            raw = json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path == "/v1/health":
                self._send_json(200, node.probe_health())
            elif self.path.startswith("/v1/steps/"):
                corr = self.path.split("/v1/steps/", 1)[1]
                code, body = node.get_step_status(corr)
                self._send_json(code, body)
            elif self.path == "/v1/diagnostics":
                self._send_json(
                    200,
                    {
                        "robot_id": node.robot_id,
                        "middleware": node.middleware,
                        "ros_domain_id": node.domain_id,
                        "medkit_endpoint": "http://127.0.0.1:8085/api/v1",
                        "foxglove_ws_url": "ws://127.0.0.1:8765",
                        "ros_clock_ns": node.clock_ns,
                    },
                )
            else:
                self._send_json(404, {"detail": "not found"})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw.decode("utf-8"))
            if self.path == "/v1/steps/execute":
                code, body = node.execute_step(payload)
                self._send_json(code, body)
            elif self.path.startswith("/v1/steps/") and self.path.endswith("/cancel"):
                corr = self.path[len("/v1/steps/") : -len("/cancel")]
                code, body = node.cancel_step(corr, str(payload.get("reason", "cancelled")))
                self._send_json(code, body)
            else:
                self._send_json(404, {"detail": "not found"})

    server = ThreadingHTTPServer((host, port), _Handler)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    serve_worker(
        host=os.environ.get("ROBOTOPS_LISTEN_HOST", "127.0.0.1"),
        port=int(os.environ.get("ROBOTOPS_LISTEN_PORT", "19220")),
    )
