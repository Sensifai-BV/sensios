"""Deterministic message & state translator between ROS 1 Noetic and ROS 2 / Canonical."""

from __future__ import annotations

import math
from typing import Any

from robotops_contracts import (
    ClockSource,
    MissionState,
    OperationalEnvelope,
    StepSpec,
    validate_finite_float,
)

# Canonical actionlib_msgs/GoalStatus integers -> RobotOps MissionState
_ACTIONLIB_TO_FSM: dict[int, MissionState] = {
    0: MissionState.QUEUED,        # PENDING
    1: MissionState.RUNNING,       # ACTIVE
    2: MissionState.CANCELLED,     # PREEMPTED
    3: MissionState.SUCCEEDED,     # SUCCEEDED
    4: MissionState.FAILED,        # ABORTED
    5: MissionState.REJECTED,      # REJECTED
    6: MissionState.CANCEL_REQUESTED,  # PREEMPTING
    7: MissionState.CANCEL_REQUESTED,  # RECALLING
    8: MissionState.CANCELLED,     # RECALLED
    9: MissionState.OUTCOME_UNKNOWN,   # LOST
}


def map_ros1_actionlib_state(goal_status: int) -> MissionState:
    """Map ROS 1 actionlib GoalStatus integer cleanly into 16-state RobotOps FSM."""
    return _ACTIONLIB_TO_FSM.get(goal_status, MissionState.OUTCOME_UNKNOWN)


def translate_ros1_odom_to_pose(ros1_odom: dict[str, Any]) -> list[float]:
    """Convert ROS 1 nav_msgs/Odometry JSON into planar [x, y, yaw_rad]."""
    pose_block = ros1_odom.get("pose", {}).get("pose", {})
    pos = pose_block.get("position", {})
    ori = pose_block.get("orientation", {})
    x = validate_finite_float(float(pos.get("x", 0.0)), field_name="odom.x")
    y = validate_finite_float(float(pos.get("y", 0.0)), field_name="odom.y")
    qx = float(ori.get("x", 0.0))
    qy = float(ori.get("y", 0.0))
    qz = float(ori.get("z", 0.0))
    qw = float(ori.get("w", 1.0))
    siny_cosp = 2.0 * (qw * qz + qx * qy)
    cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
    yaw = math.atan2(siny_cosp, cosy_cosp)
    return [x, y, yaw]


def translate_canonical_twist_to_ros1(
    *,
    linear_mps: float,
    angular_rps: float,
    envelope: OperationalEnvelope,
    use_sim_clock: bool = False,
) -> dict[str, Any]:
    """Clamp & serialize canonical motion command for ROS 1 mux publisher."""
    lin = validate_finite_float(linear_mps, field_name="linear_mps")
    ang = validate_finite_float(angular_rps, field_name="angular_rps")
    clamped_lin = max(-envelope.max_linear_mps, min(envelope.max_linear_mps, lin))
    clamped_ang = max(-envelope.max_angular_rps, min(envelope.max_angular_rps, ang))
    return {
        "mux_topic": envelope.mux_cmd_topic or "/kb_teleop/cmd_vel",
        "clock_source": ClockSource.ROS_CLOCK.value if use_sim_clock else ClockSource.WALL.value,
        "twist": {
            "linear": {"x": clamped_lin, "y": 0.0, "z": 0.0},
            "angular": {"x": 0.0, "y": 0.0, "z": clamped_ang},
        },
    }


def translate_ros1_skill_to_step(
    *,
    step_id: str,
    skill_name: str,
    args: dict[str, Any],
    mux_cmd_topic: str = "/kb_teleop/cmd_vel",
    use_sim_clock: bool = True,
) -> StepSpec:
    """Convert EdgeVLA-ROS1 style skill payload into canonical StepSpec."""
    safe_args = {str(k): v for k, v in args.items()}
    return StepSpec(
        step_id=step_id,
        capability_id=f"ros1.{skill_name}@1.0.0",
        params=safe_args,
        idempotent=skill_name in {"stop", "inspect", "look"},
        timeout_s=float(safe_args.get("timeout_s", 15.0)),
        max_stale_ms=2000,
        clock_source=ClockSource.ROS_CLOCK if use_sim_clock else ClockSource.WALL,
        mux_cmd_topic=mux_cmd_topic,
    )
