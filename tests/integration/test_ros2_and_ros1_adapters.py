"""Integration tests: Real ROS 2 Lyrical, Jazzy & ROS 1 Noetic containers."""

from __future__ import annotations

import asyncio
import subprocess
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from robotops_adapter_sdk import HttpAdapterClient, run_adapter_conformance_suite
from robotops_contracts import MiddlewareKind

ROOT_DIR = Path(__file__).resolve().parents[2]
ROS2_SRC = ROOT_DIR / "adapters" / "ros2" / "src" / "robotops_ros2"
ROS1_DIR = ROOT_DIR / "adapters" / "ros1_noetic"


def _wait_health(
    base_url: str, *, require_ping: bool = True, timeout_s: float = 35.0
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last_err = ""
    while time.monotonic() < deadline:
        try:
            with httpx.Client(trust_env=False, timeout=2.0) as client:
                resp = client.get(f"{base_url}/v1/health")
                if resp.status_code == 200:
                    data = resp.json()
                    if not require_ping or (
                        data.get("active_health_ping_ok") and data.get("freshness_ms", 99999) < 5000
                    ):
                        return dict(data)
                    last_err = f"health ping not ready: {data}"
        except httpx.HTTPError as exc:
            last_err = str(exc)
        time.sleep(0.5)
    raise RuntimeError(f"Adapter {base_url} failed to become ready ({last_err})")


def _start_ros2_container(distro: str, image: str, host_port: int, domain_id: int) -> str:
    cname = f"robotops-test-ros2-{distro}-{uuid.uuid4().hex[:8]}"
    cmd = (
        f"source /opt/ros/{distro}/setup.bash && "
        "python3 /opt/robotops_ros2/demo_target_node.py & "
        "sleep 1 && "
        "python3 /opt/robotops_ros2/worker_ros2.py"
    )
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            cname,
            "-e",
            f"ROBOTOPS_ROS_DISTRO={distro}",
            "-e",
            f"ROS_DOMAIN_ID={domain_id}",
            "-e",
            "ROBOTOPS_USE_SIM_TIME=1",
            "-e",
            "ROBOTOPS_LISTEN_HOST=0.0.0.0",
            "-e",
            "ROBOTOPS_LISTEN_PORT=19220",
            "-p",
            f"127.0.0.1:{host_port}:19220",
            "-v",
            f"{ROS2_SRC}:/opt/robotops_ros2:ro",
            image,
            "bash",
            "-lc",
            cmd,
        ],
        check=True,
        capture_output=True,
    )
    return cname


@pytest.fixture(scope="module")
def lyrical_container() -> Iterator[tuple[str, str]]:
    cname = _start_ros2_container("lyrical", "ros:lyrical-ros-base", 29220, 42)
    try:
        base_url = "http://127.0.0.1:29220"
        _wait_health(base_url, require_ping=True, timeout_s=40.0)
        yield cname, base_url
    finally:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)


@pytest.fixture(scope="module")
def jazzy_container() -> Iterator[tuple[str, str]]:
    cname = _start_ros2_container("jazzy", "ros:jazzy-ros-base", 29221, 43)
    try:
        base_url = "http://127.0.0.1:29221"
        _wait_health(base_url, require_ping=True, timeout_s=40.0)
        yield cname, base_url
    finally:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)


@pytest.fixture(scope="module")
def ros1_container() -> Iterator[tuple[str, str]]:
    cname = f"robotops-test-ros1-{uuid.uuid4().hex[:8]}"
    cmd = (
        "source /opt/ros/noetic/setup.bash && "
        "roscore & "
        "sleep 2 && "
        "python3 /opt/robotops_ros1/demo_target_ros1.py & "
        "sleep 1 && "
        "python3 /opt/robotops_ros1/worker_ros1.py"
    )
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            cname,
            "-e",
            "ROBOTOPS_LISTEN_HOST=0.0.0.0",
            "-e",
            "ROBOTOPS_LISTEN_PORT=19111",
            "-p",
            "127.0.0.1:29111:19111",
            "-v",
            f"{ROS1_DIR}:/opt/robotops_ros1:ro",
            "edgevla-ros1:dev",
            "bash",
            "-lc",
            cmd,
        ],
        check=True,
        capture_output=True,
    )
    try:
        base_url = "http://127.0.0.1:29111"
        _wait_health(base_url, require_ping=True, timeout_s=45.0)
        yield cname, base_url
    finally:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)


async def test_ros2_lyrical_conformance_and_sigkill_ghost_detection(
    lyrical_container: tuple[str, str],
) -> None:
    cname, base_url = lyrical_container
    client = HttpAdapterClient(base_url=base_url, robot_id="rob-lyrical-1")
    report = await run_adapter_conformance_suite(
        client,
        robot_id="rob-lyrical-1",
        org_id="org-alpha",
        workspace_id="ws-sim",
        site_id="site-1",
        capability_id="nav.navigate_to_pose@1.0.0",
        safe_params={"linear_mps": 0.4, "angular_rps": 0.1},
    )
    assert report.middleware == MiddlewareKind.ROS2_LYRICAL
    assert report.all_passed, [c for c in report.checks if not c.passed]

    async with httpx.AsyncClient(trust_env=False, timeout=3.0) as http_cli:
        diag = (await http_cli.get(f"{base_url}/v1/diagnostics")).json()
        assert diag["middleware"] == "ros2_lyrical"
        assert diag["ros_clock_ns"] is not None

    # SIGKILL the robot target node and prove active health probe detects outage immediately.
    await asyncio.to_thread(
        subprocess.run,
        ["docker", "exec", cname, "pkill", "-9", "-f", "demo_target_node.py"],
        check=True,
        capture_output=True,
    )
    h_after = await client.health_probe()
    assert h_after.active_health_ping_ok is False
    assert h_after.ros_ok is False


async def test_ros2_jazzy_conformance_and_diagnostics(
    jazzy_container: tuple[str, str],
) -> None:
    _cname, base_url = jazzy_container
    client = HttpAdapterClient(base_url=base_url, robot_id="rob-jazzy-1")
    report = await run_adapter_conformance_suite(
        client,
        robot_id="rob-jazzy-1",
        org_id="org-alpha",
        workspace_id="ws-sim",
        site_id="site-1",
        capability_id="nav.navigate_to_pose@1.0.0",
        safe_params={"linear_mps": 0.3, "angular_rps": 0.0},
    )
    assert report.middleware == MiddlewareKind.ROS2_JAZZY
    assert report.all_passed, [c for c in report.checks if not c.passed]


async def test_ros1_noetic_isolated_bridge_conformance_and_sigkill(
    ros1_container: tuple[str, str],
) -> None:
    cname, base_url = ros1_container
    client = HttpAdapterClient(base_url=base_url, robot_id="rob-ros1-1")
    report = await run_adapter_conformance_suite(
        client,
        robot_id="rob-ros1-1",
        org_id="org-alpha",
        workspace_id="ws-sim",
        site_id="site-1",
        capability_id="ros1.navigate_to_pose@1.0.0",
        safe_params={"linear_mps": 0.3, "angular_rps": 0.2},
    )
    assert report.middleware == MiddlewareKind.ROS1_NOETIC
    assert report.all_passed, [c for c in report.checks if not c.passed]

    await asyncio.to_thread(
        subprocess.run,
        ["docker", "exec", cname, "pkill", "-9", "-f", "demo_target_ros1.py"],
        check=True,
        capture_output=True,
    )
    h_after = await client.health_probe()
    assert h_after.active_health_ping_ok is False
    assert h_after.ros_ok is False
