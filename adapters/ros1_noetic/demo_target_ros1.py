"""Real ROS 1 Noetic target robot node for isolated container verification."""

from __future__ import annotations

import json
import os
import time

import rospy
from geometry_msgs.msg import Twist
from rosgraph_msgs.msg import Clock
from std_msgs.msg import String
from std_srvs.srv import Trigger, TriggerRequest, TriggerResponse


def main() -> None:
    rospy.init_node("demo_ros1_robot", anonymous=False)
    mux_topic = os.environ.get("ROBOTOPS_MUX_CMD_TOPIC", "/kb_teleop/cmd_vel")
    step_delay_s = float(os.environ.get("ROBOTOPS_DEMO_STEP_DELAY_S", "0.05"))
    pose = [0.0, 0.0, 0.0]

    telem_pub = rospy.Publisher("/robotops/telemetry", String, queue_size=10)
    clock_pub = rospy.Publisher("/clock", Clock, queue_size=10)

    def _on_cmd(msg: Twist) -> None:
        pose[0] += float(msg.linear.x) * 0.25
        pose[2] += float(msg.angular.z) * 0.1

    rospy.Subscriber(mux_topic, Twist, _on_cmd)

    def _on_health(_req: TriggerRequest) -> TriggerResponse:
        return TriggerResponse(success=True, message="ros1 healthy")

    def _on_execute(_req: TriggerRequest) -> TriggerResponse:
        time.sleep(step_delay_s)
        pose[0] += 0.5
        return TriggerResponse(success=True, message="ros1 step reached")

    def _on_cancel(_req: TriggerRequest) -> TriggerResponse:
        return TriggerResponse(success=True, message="ros1 cancelled cleanly")

    rospy.Service("/robotops/health_ping", Trigger, _on_health)
    rospy.Service("/robotops/execute_step", Trigger, _on_execute)
    rospy.Service("/robotops/cancel_step", Trigger, _on_cancel)

    rate = rospy.Rate(10)
    tick = 0
    while not rospy.is_shutdown():
        tick += 1
        clk = Clock()
        clk.clock = rospy.Time(secs=tick // 10, nsecs=(tick % 10) * 100000000)
        clock_pub.publish(clk)
        telem_pub.publish(String(data=json.dumps({"pose": pose, "estop_asserted": "false"})))
        rate.sleep()


if __name__ == "__main__":
    main()
