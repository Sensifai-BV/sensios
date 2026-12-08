"""ROS 2 distribution support profiles and medkit/foxglove diagnostics descriptors."""

from __future__ import annotations

from dataclasses import dataclass

from robotops_contracts import MiddlewareKind, is_linux_safe_domain_id


@dataclass(frozen=True)
class ROS2DistroProfile:
    distro: str
    middleware: MiddlewareKind
    ubuntu_codename: str
    python_version: str
    support_tier: str
    eol_year: int
    enterprise_lts_supported: bool
    rmw_defaults: tuple[str, ...]


DISTRO_PROFILES: dict[MiddlewareKind, ROS2DistroProfile] = {
    MiddlewareKind.ROS2_LYRICAL: ROS2DistroProfile(
        distro="lyrical",
        middleware=MiddlewareKind.ROS2_LYRICAL,
        ubuntu_codename="26.04-resolute",
        python_version="3.12+",
        support_tier="primary_lts",
        eol_year=2031,
        enterprise_lts_supported=True,
        rmw_defaults=("rmw_fastrtps_cpp", "rmw_zenoh_cpp", "rmw_cyclonedds_cpp"),
    ),
    MiddlewareKind.ROS2_JAZZY: ROS2DistroProfile(
        distro="jazzy",
        middleware=MiddlewareKind.ROS2_JAZZY,
        ubuntu_codename="24.04-noble",
        python_version="3.12",
        support_tier="primary_lts",
        eol_year=2029,
        enterprise_lts_supported=True,
        rmw_defaults=("rmw_fastrtps_cpp", "rmw_cyclonedds_cpp"),
    ),
    MiddlewareKind.ROS2_HUMBLE: ROS2DistroProfile(
        distro="humble",
        middleware=MiddlewareKind.ROS2_HUMBLE,
        ubuntu_codename="22.04-jammy",
        python_version="3.10",
        support_tier="secondary_lts_compat",
        eol_year=2027,
        enterprise_lts_supported=True,
        rmw_defaults=("rmw_cyclonedds_cpp", "rmw_fastrtps_cpp"),
    ),
}


def get_distro_profile(middleware: MiddlewareKind) -> ROS2DistroProfile:
    """Return validated ROS 2 profile; rejects STS Kilted explicitly."""
    if middleware not in DISTRO_PROFILES:
        raise ValueError(
            f"Unsupported or non-LTS ROS 2 middleware target: {middleware.value!r}"
        )
    return DISTRO_PROFILES[middleware]


def build_diagnostics_manifest(
    *,
    robot_id: str,
    middleware: MiddlewareKind,
    domain_id: int,
    medkit_base_url: str | None = None,
    foxglove_ws_url: str | None = None,
) -> dict[str, object]:
    """Build ROS 2 diagnostics integration descriptor (ros2_medkit + foxglove_bridge)."""
    profile = get_distro_profile(middleware)
    return {
        "robot_id": robot_id,
        "middleware": middleware.value,
        "distro": profile.distro,
        "ros_domain_id": domain_id,
        "domain_id_linux_safe": is_linux_safe_domain_id(domain_id),
        "medkit": {
            "enabled": bool(medkit_base_url),
            "endpoint": medkit_base_url or "http://127.0.0.1:8085/api/v1",
            "capabilities": ["node_health", "param_inspect", "log_tail"],
        },
        "foxglove_bridge": {
            "enabled": bool(foxglove_ws_url),
            "ws_url": foxglove_ws_url or "ws://127.0.0.1:8765",
            "live_topic_streaming": True,
        },
    }
