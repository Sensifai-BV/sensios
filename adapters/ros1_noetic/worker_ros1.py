"""Isolated Python 3.8 ROS 1 Noetic worker node running ONLY inside Noetic container."""

from __future__ import annotations

import json
import math
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple

import rospy
from geometry_msgs.msg import Twist
from rosgraph_msgs.msg import Clock
from std_msgs.msg import String
from std_srvs.srv import Trigger


class RobotOpsROS1Worker:
    """Bridges RobotOps HTTP JSON RPCs onto isolated ROS 1 Noetic rospy primitives."""

    def __init__(self) -> None:
        rospy.init_node("robotops_ros1_bridge", anonymous=False, disable_signals=True)
        self.adapter_id = os.environ.get("ROBOTOPS_ADAPTER_ID", "adp-ros1-noetic")
        self.adapter_version = "1.0.0"
        self.mux_cmd_topic = os.environ.get("ROBOTOPS_MUX_CMD_TOPIC", "/kb_teleop/cmd_vel")
        self.health_service = os.environ.get("ROBOTOPS_HEALTH_SERVICE", "/robotops/health_ping")
        self.step_service = os.environ.get("ROBOTOPS_STEP_SERVICE", "/robotops/execute_step")
        self.cancel_service = os.environ.get("ROBOTOPS_CANCEL_SERVICE", "/robotops/cancel_step")
        self.telemetry_topic = os.environ.get("ROBOTOPS_TELEMETRY_TOPIC", "/robotops/telemetry")

        self.lock = threading.Lock()
        self.last_telemetry_mono: Optional[float] = None
        self.last_pose: List[float] = [0.0, 0.0, 0.0]
        self.estop_asserted: str = "false"
        self.clock_ns: Optional[int] = None
        self.max_fencing_token: int = 0
        self.active_correlation_id: Optional[str] = None
        self.steps: Dict[str, Dict[str, Any]] = {}

        self.cmd_pub = rospy.Publisher(self.mux_cmd_topic, Twist, queue_size=10)
        rospy.Subscriber(self.telemetry_topic, String, self._on_telemetry)
        rospy.Subscriber("/clock", Clock, self._on_clock)

    def _on_telemetry(self, msg: String) -> None:
        with self.lock:
            self.last_telemetry_mono = time.monotonic()
            try:
                data = json.loads(msg.data)
                pose = data.get("pose")
                if isinstance(pose, list) and len(pose) >= 3:
                    self.last_pose = [float(x) for x in pose[:3]]
                if "estop_asserted" in data:
                    self.estop_asserted = str(data["estop_asserted"]).lower()
            except ValueError:
                pass

    def _on_clock(self, msg: Clock) -> None:
        with self.lock:
            self.clock_ns = int(msg.clock.secs) * 1000000000 + int(msg.clock.nsecs)

    def _call_trigger(self, srv_name: str, timeout_s: float = 1.2) -> Tuple[bool, str]:
        try:
            rospy.wait_for_service(srv_name, timeout=timeout_s)
            proxy = rospy.ServiceProxy(srv_name, Trigger)
            resp = proxy()
            return bool(resp.success), str(resp.message)
        except Exception as exc:
            return False, str(exc)

    def probe_health(self) -> Dict[str, Any]:
        ping_ok, _msg = self._call_trigger(self.health_service, timeout_s=1.2)
        with self.lock:
            if self.last_telemetry_mono is None:
                freshness_ms = 999999
            else:
                freshness_ms = max(0, int((time.monotonic() - self.last_telemetry_mono) * 1000))
            pose = list(self.last_pose)
            estop = self.estop_asserted
            active_corr = self.active_correlation_id
        return {
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "middleware": "ros1_noetic",
            "ros_ok": ping_ok,
            "active_health_ping_ok": ping_ok,
            "freshness_ms": freshness_ms,
            "estop_asserted": estop,
            "pose": pose,
            "active_correlation_id": active_corr,
            "capabilities": [
                "ros1.navigate_to_pose@1.0.0",
                "ros1.stop@1.0.0",
            ],
        }

    def execute_step(self, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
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
                return 409, {"detail": "stale fencing_token"}
            self.max_fencing_token = token
            self.active_correlation_id = corr
            self.steps[corr] = {
                "step_correlation_id": corr,
                "state": "RUNNING",
                "message": "dispatched to ROS 1 Noetic worker",
                "pose": list(self.last_pose),
                "postcondition_met": None,
                "evidence": {"mux_cmd_topic": self.mux_cmd_topic, "ros_clock_ns": self.clock_ns},
            }

        if env.get("mux_cmd_topic") and params.get("cmd_topic") == "/cmd_vel":
            with self.lock:
                self.steps[corr]["state"] = "FAILED"
                self.steps[corr]["message"] = "blocked raw /cmd_vel mux bypass"
                self.active_correlation_id = None
            return 200, dict(self.steps[corr])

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

        ok, msg = self._call_trigger(
            self.step_service, timeout_s=min(4.0, float(env.get("timeout_s", 5.0)))
        )
        self.cmd_pub.publish(Twist())

        with self.lock:
            current_state = self.steps[corr]["state"]
            if current_state in {"CANCELLED", "CANCEL_REQUESTED"}:
                final_state = "CANCELLED"
                postcond: Optional[bool] = False
            elif ok:
                final_state = "SUCCEEDED"
                postcond = True
            else:
                final_state = "OUTCOME_UNKNOWN" if "timeout" in msg.lower() else "FAILED"
                postcond = False
            self.steps[corr] = {
                "step_correlation_id": corr,
                "state": final_state,
                "message": msg,
                "pose": list(self.last_pose),
                "postcondition_met": postcond,
                "evidence": {"mux_cmd_topic": self.mux_cmd_topic, "ros_clock_ns": self.clock_ns},
            }
            if self.active_correlation_id == corr:
                self.active_correlation_id = None
            return 200, dict(self.steps[corr])

    def get_step_status(self, corr: str) -> Tuple[int, Dict[str, Any]]:
        with self.lock:
            if corr not in self.steps:
                return 404, {"detail": "unknown step_correlation_id"}
            return 200, dict(self.steps[corr])

    def cancel_step(self, corr: str, reason: str) -> Tuple[int, Dict[str, Any]]:
        with self.lock:
            rec = self.steps.get(corr)
            if rec is None:
                return 404, {"detail": "unknown step_correlation_id"}
            if rec["state"] in {"SUCCEEDED", "FAILED", "CANCELLED"}:
                return 200, {
                    "step_correlation_id": corr,
                    "cancelled": False,
                    "terminal_state": rec["state"],
                    "message": "already terminal: " + reason,
                }
            rec["state"] = "CANCELLED"
            rec["message"] = "cancelled: " + reason
            rec["postcondition_met"] = False
            if self.active_correlation_id == corr:
                self.active_correlation_id = None
        self.cmd_pub.publish(Twist())
        self._call_trigger(self.cancel_service, timeout_s=1.0)
        return 200, {
            "step_correlation_id": corr,
            "cancelled": True,
            "terminal_state": "CANCELLED",
            "message": reason,
        }


def serve_worker(host: str = "127.0.0.1", port: int = 19111) -> None:
    worker = RobotOpsROS1Worker()

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, body: Dict[str, Any]) -> None:
            raw = json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path == "/v1/health":
                self._send_json(200, worker.probe_health())
            elif self.path.startswith("/v1/steps/"):
                corr = self.path.split("/v1/steps/", 1)[1]
                code, body = worker.get_step_status(corr)
                self._send_json(code, body)
            else:
                self._send_json(404, {"detail": "not found"})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw.decode("utf-8"))
            if self.path == "/v1/steps/execute":
                code, body = worker.execute_step(payload)
                self._send_json(code, body)
            elif self.path.startswith("/v1/steps/") and self.path.endswith("/cancel"):
                corr = self.path[len("/v1/steps/") : -len("/cancel")]
                code, body = worker.cancel_step(corr, str(payload.get("reason", "cancelled")))
                self._send_json(code, body)
            else:
                self._send_json(404, {"detail": "not found"})

    server = ThreadingHTTPServer((host, port), _Handler)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    serve_worker(
        host=os.environ.get("ROBOTOPS_LISTEN_HOST", "127.0.0.1"),
        port=int(os.environ.get("ROBOTOPS_LISTEN_PORT", "19111")),
    )
