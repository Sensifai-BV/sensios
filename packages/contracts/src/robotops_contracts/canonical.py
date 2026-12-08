"""Canonical RobotIdentity, CapabilityDescriptor, Domain ID, and Envelope contracts."""

from __future__ import annotations

import math
import re
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CONTRACT_VERSION = "robotops.canonical/1.0.0"

_SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?$")
_CAP_ID_RE = re.compile(
    r"^[a-z0-9][a-z0-9._-]*@(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?$"
)
_FORBIDDEN_RAW_TARGETS = frozenset({"*", "/*", "/cmd_vel", "publish_any_topic"})


class MiddlewareKind(StrEnum):
    """Supported adapter middleware profiles (Kilted STS excluded from Enterprise LTS)."""

    ROS2_LYRICAL = "ros2_lyrical"
    ROS2_JAZZY = "ros2_jazzy"
    ROS2_HUMBLE = "ros2_humble"
    ROS1_NOETIC = "ros1_noetic"
    VDA5050_V3 = "vda5050_v3"
    ISO21423 = "iso21423"
    OPEN_RMF = "open_rmf"


class ConnectionState(StrEnum):
    """Live edge/robot connectivity state."""

    ONLINE = "online"
    DEGRADED = "degraded"
    OFFLINE = "offline"
    STALE = "stale"


class CapabilityMode(StrEnum):
    OBSERVE = "observe"
    SIMULATE = "simulate"
    COMMAND = "command"
    MISSION = "mission"


class RiskClass(StrEnum):
    READ = "read"
    LOW_MOTION = "low_motion"
    HIGH_RISK_ACTUATION = "high_risk_actuation"
    DESTRUCTIVE = "destructive"


class CapabilityStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"


class ClockSource(StrEnum):
    WALL = "wall"
    ROS_CLOCK = "ros_clock"


def is_linux_safe_domain_id(domain_id: int) -> bool:
    """Return True if ROS_DOMAIN_ID falls within Linux safe ranges (0-101 or 215-232)."""
    return (0 <= domain_id <= 101) or (215 <= domain_id <= 232)


def validate_finite_float(value: float, *, field_name: str) -> float:
    """Reject NaN/Inf floats across robotics control contracts."""
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be finite, got {value!r}")
    return value


def compute_truthful_capability_status(
    *,
    topic_or_endpoint_present: bool,
    active_health_ping_ok: bool,
    freshness_ms: int,
    max_stale_ms: int,
    dependency_errors: tuple[str, ...] = (),
) -> CapabilityStatus:
    """Determine truthful capability readiness.

    Safety invariant: topic presence or passive DDS wait_for_server() NEVER yields
    AVAILABLE unless an active short-deadline health RPC succeeded and telemetry is fresh.
    """
    if not topic_or_endpoint_present or not active_health_ping_ok:
        return CapabilityStatus.UNAVAILABLE
    if freshness_ms > max_stale_ms:
        return CapabilityStatus.UNAVAILABLE
    if dependency_errors:
        return CapabilityStatus.DEGRADED
    return CapabilityStatus.AVAILABLE


class VendorMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    oem: str = Field(min_length=1, max_length=120)
    model: str = Field(min_length=1, max_length=120)
    serial: str = Field(min_length=1, max_length=120)
    firmware: str = Field(default="unknown", min_length=1, max_length=120)


class OperationalEnvelope(BaseModel):
    """Physical safety & mux bounds enforced deterministically before actuation dispatch."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_linear_mps: float = Field(gt=0.0, le=5.0)
    max_angular_rps: float = Field(gt=0.0, le=6.2832)
    max_payload_kg: float = Field(default=0.0, ge=0.0, le=2000.0)
    allowed_zones: list[str] = Field(default_factory=list, max_length=64)
    mux_cmd_topic: str | None = Field(default=None, min_length=1, max_length=256)
    uses_sim_clock: bool = False

    @field_validator("max_linear_mps", "max_angular_rps", "max_payload_kg")
    @classmethod
    def _check_finite(cls, v: float, info: Any) -> float:
        return validate_finite_float(v, field_name=info.field_name)


class NativeROSBinding(BaseModel):
    """Allowlisted underlying ROS / fleet interface; raw wildcard topic publishing is prohibited."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    interface_kind: Literal[
        "ros2_action",
        "ros2_service",
        "ros1_actionlib",
        "ros1_skill_topic",
        "vda5050_order",
    ]
    target_name: str = Field(min_length=1, max_length=256)
    health_ping_service: str = Field(min_length=1, max_length=256)
    required_topics: list[str] = Field(default_factory=list)
    safety_override_note: str = Field(default="", max_length=512)

    @field_validator("target_name", "health_ping_service")
    @classmethod
    def _no_raw_wildcard(cls, v: str) -> str:
        stripped = v.strip()
        if stripped in _FORBIDDEN_RAW_TARGETS or "*" in stripped:
            raise ValueError(f"Forbidden raw/wildcard ROS binding target: {stripped!r}")
        return stripped


class CapabilityDescriptor(BaseModel):
    """Versioned canonical capability with typed schema, explicit idempotency, and freshness SLA."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    capability_id: str = Field(description="Canonical name@semver identifier")
    supported_modes: list[CapabilityMode] = Field(min_length=1)
    risk_class: RiskClass
    status: CapabilityStatus = CapabilityStatus.UNAVAILABLE
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    preconditions: list[str] = Field(default_factory=list)
    postconditions: list[str] = Field(default_factory=list)
    idempotent: bool
    timeout_s: float = Field(gt=0.0, le=86400.0)
    max_stale_ms: int = Field(default=1000, ge=50, le=60000)
    clock_source: ClockSource = ClockSource.WALL
    cancellation_supported: bool = True
    required_evidence: list[str] = Field(default_factory=list)
    native_ros_binding: NativeROSBinding

    @field_validator("capability_id")
    @classmethod
    def _validate_cap_id(cls, v: str) -> str:
        if not _CAP_ID_RE.match(v):
            raise ValueError(f"capability_id must match name@semver, got {v!r}")
        return v

    @field_validator("timeout_s")
    @classmethod
    def _validate_timeout_finite(cls, v: float) -> float:
        return validate_finite_float(v, field_name="timeout_s")


class CanonicalRobot(BaseModel):
    """Authoritative platform representation of a registered robot bound to an Org/Site/Gateway."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: str = Field(default=CONTRACT_VERSION)
    robot_id: str = Field(min_length=3, max_length=128)
    org_id: str = Field(min_length=1, max_length=128)
    workspace_id: str = Field(min_length=1, max_length=128)
    site_id: str = Field(min_length=1, max_length=128)
    fleet_id: str = Field(min_length=1, max_length=128)
    gateway_id: str = Field(min_length=1, max_length=128)
    adapter_id: str = Field(min_length=1, max_length=128)
    adapter_version: str
    middleware: MiddlewareKind
    ros_domain_id: int | None = Field(default=None, ge=0, le=232)
    allow_ephemeral_domain_override: bool = False
    vendor_metadata: VendorMetadata
    connection_state: ConnectionState = ConnectionState.OFFLINE
    telemetry_freshness_ms: int = Field(ge=0)
    active_health_ping_ok: bool = False
    active_health_ping_at: datetime | None = None
    estop_asserted: Literal["true", "false", "unknown"] = "unknown"
    operational_envelope: OperationalEnvelope
    capabilities: list[CapabilityDescriptor] = Field(default_factory=list)
    provenance_timestamp: datetime

    @field_validator("adapter_version")
    @classmethod
    def _validate_adapter_semver(cls, v: str) -> str:
        if not _SEMVER_RE.match(v):
            raise ValueError(f"adapter_version must be SemVer, got {v!r}")
        return v

    @model_validator(mode="after")
    def _validate_domain_and_safety(self) -> CanonicalRobot:
        if self.ros_domain_id is not None and not is_linux_safe_domain_id(self.ros_domain_id):
            if not self.allow_ephemeral_domain_override:
                raise ValueError(
                    f"ROS_DOMAIN_ID {self.ros_domain_id} collides with Linux ephemeral port range "
                    "(safe Linux ranges: 0-101 and 215-232 inclusive)"
                )
        return self
