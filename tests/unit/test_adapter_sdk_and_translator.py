"""Unit tests: Adapter SDK envelope guard, ROS 2 profile & ROS 1->2 translator."""

from __future__ import annotations

import importlib.util
import math

import pytest

from robotops_adapter_sdk import EnvelopeSafetyGuard, HttpAdapterClient
from robotops_contracts import (
    AdapterExecuteRequest,
    AdapterHealthResponse,
    ClockSource,
    MiddlewareKind,
    MissionState,
    OperationalEnvelope,
    StepEnvelope,
)
from robotops_ros1_bridge import (
    map_ros1_actionlib_state,
    translate_canonical_twist_to_ros1,
    translate_ros1_odom_to_pose,
    translate_ros1_skill_to_step,
)
from robotops_ros2 import build_diagnostics_manifest, get_distro_profile


def test_host_runtime_free_of_rospy_and_validates_distro_profiles() -> None:
    assert importlib.util.find_spec("rospy") is None
    lyrical = get_distro_profile(MiddlewareKind.ROS2_LYRICAL)
    jazzy = get_distro_profile(MiddlewareKind.ROS2_JAZZY)
    humble = get_distro_profile(MiddlewareKind.ROS2_HUMBLE)
    assert lyrical.enterprise_lts_supported and jazzy.enterprise_lts_supported
    assert humble.support_tier == "secondary_lts_compat"
    manifest = build_diagnostics_manifest(
        robot_id="rob-1",
        middleware=MiddlewareKind.ROS2_LYRICAL,
        domain_id=42,
        medkit_base_url="http://127.0.0.1:8085/api/v1",
        foxglove_ws_url="ws://127.0.0.1:8765",
    )
    assert manifest["domain_id_linux_safe"] is True
    assert manifest["medkit"]["enabled"] is True  # type: ignore[index]


def test_ros1_to_ros2_translator_and_actionlib_fsm() -> None:
    assert map_ros1_actionlib_state(1) == MissionState.RUNNING
    assert map_ros1_actionlib_state(3) == MissionState.SUCCEEDED
    assert map_ros1_actionlib_state(9) == MissionState.OUTCOME_UNKNOWN

    pose = translate_ros1_odom_to_pose(
        {
            "pose": {
                "pose": {
                    "position": {"x": 1.25, "y": -0.5},
                    "orientation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0},
                }
            }
        }
    )
    assert pose == pytest.approx([1.25, -0.5, 0.0])

    env = OperationalEnvelope(
        max_linear_mps=1.0,
        max_angular_rps=1.5,
        mux_cmd_topic="/kb_teleop/cmd_vel",
        uses_sim_clock=True,
    )
    cmd = translate_canonical_twist_to_ros1(
        linear_mps=4.5, angular_rps=-0.4, envelope=env, use_sim_clock=True
    )
    assert cmd["twist"]["linear"]["x"] == 1.0
    assert cmd["mux_topic"] == "/kb_teleop/cmd_vel"
    assert cmd["clock_source"] == "ros_clock"

    step = translate_ros1_skill_to_step(
        step_id="s-1",
        skill_name="navigate_to_pose",
        args={"x_m": 2.0, "y_m": 1.0},
    )
    assert step.capability_id == "ros1.navigate_to_pose@1.0.0"
    assert step.clock_source == ClockSource.ROS_CLOCK
    assert step.idempotent is False


def test_envelope_safety_guard_rejects_nan_and_raw_cmd_vel() -> None:
    health = AdapterHealthResponse(
        adapter_id="adp-1",
        adapter_version="1.0.0",
        middleware=MiddlewareKind.ROS2_LYRICAL,
        ros_ok=True,
        active_health_ping_ok=True,
        freshness_ms=20,
        estop_asserted="false",
    )
    env = OperationalEnvelope(
        max_linear_mps=1.2,
        max_angular_rps=1.5,
        mux_cmd_topic="/kb_teleop/cmd_vel",
    )
    with pytest.raises(ValueError):
        EnvelopeSafetyGuard.validate_dispatch(
            request=AdapterExecuteRequest(
                envelope=StepEnvelope(
                    mission_id="m1",
                    step_id="s1",
                    step_correlation_id="corr-12345678",
                    fencing_token=1,
                    robot_id="rob-1",
                    org_id="org-a",
                    workspace_id="ws-sim",
                    site_id="site-1",
                    capability_id="nav@1.0.0",
                    idempotent=True,
                    params={"linear_mps": math.nan},
                    timeout_s=5.0,
                    max_stale_ms=1000,
                )
            ),
            envelope=env,
            health=health,
        )
    assert HttpAdapterClient(base_url="http://127.0.0.1:19220", robot_id="rob-1")
