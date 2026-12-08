"""Contract and Mission FSM conformance tests (robotops-contracts)."""

from __future__ import annotations

import json
import math
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from robotops_contracts import (
    ALLOWED_TRANSITIONS,
    RECONCILIATION_LOCKED_STATES,
    TERMINAL_STATES,
    CanonicalRobot,
    CapabilityDescriptor,
    CapabilityMode,
    CapabilityStatus,
    ClockSource,
    IllegalMissionTransitionError,
    MiddlewareKind,
    MissionSpec,
    MissionState,
    NativeROSBinding,
    OperationalEnvelope,
    PolicyActionRef,
    PolicyChecksSnapshot,
    PolicyDecisionLog,
    PrincipalContext,
    RiskClass,
    StepSpec,
    VendorMetadata,
    assert_transition,
    can_auto_retry,
    compute_approval_digest,
    compute_truthful_capability_status,
    export_json_schemas,
    export_typescript_contracts,
    is_linux_safe_domain_id,
    validate_fsm_completeness,
)


def _sample_capability(
    *,
    cap_id: str = "nav.navigate_to_pose@1.0.0",
    idempotent: bool = False,
    target_name: str = "/navigate_to_pose",
) -> CapabilityDescriptor:
    return CapabilityDescriptor(
        capability_id=cap_id,
        supported_modes=[CapabilityMode.SIMULATE, CapabilityMode.MISSION],
        risk_class=RiskClass.HIGH_RISK_ACTUATION,
        status=CapabilityStatus.AVAILABLE,
        idempotent=idempotent,
        timeout_s=60.0,
        max_stale_ms=500,
        clock_source=ClockSource.ROS_CLOCK,
        cancellation_supported=True,
        required_evidence=["final_pose", "mcap_slice"],
        native_ros_binding=NativeROSBinding(
            interface_kind="ros2_action",
            target_name=target_name,
            health_ping_service="/robotops/controller_health",
            required_topics=["/odom"],
        ),
    )


def test_16_state_fsm_completeness_and_cancel_race() -> None:
    validate_fsm_completeness()
    assert len(MissionState) == 16
    assert assert_transition(MissionState.DRAFT, MissionState.VALIDATING) == MissionState.VALIDATING
    assert (
        assert_transition(MissionState.CANCEL_REQUESTED, MissionState.SUCCEEDED)
        == MissionState.SUCCEEDED
    )
    assert (
        assert_transition(MissionState.OUTCOME_UNKNOWN, MissionState.RECONCILIATION_REQUIRED)
        == MissionState.RECONCILIATION_REQUIRED
    )


@pytest.mark.parametrize("bad_target", [MissionState.QUEUED, MissionState.RUNNING])
def test_non_idempotent_and_locked_states_forbid_auto_retry(bad_target: MissionState) -> None:
    assert can_auto_retry(state=MissionState.OUTCOME_UNKNOWN, idempotent=True) is False
    assert can_auto_retry(state=MissionState.RECONCILIATION_REQUIRED, idempotent=True) is False
    assert can_auto_retry(state=MissionState.TIMED_OUT, idempotent=False) is False
    assert can_auto_retry(state=MissionState.RUNNING, idempotent=False) is False
    assert can_auto_retry(state=MissionState.RUNNING, idempotent=True) is True

    for locked in RECONCILIATION_LOCKED_STATES:
        with pytest.raises(IllegalMissionTransitionError):
            assert_transition(locked, bad_target)

    for term in TERMINAL_STATES:
        assert ALLOWED_TRANSITIONS[term] == frozenset()


def test_linux_safe_ros_domain_id_validator() -> None:
    assert is_linux_safe_domain_id(0)
    assert is_linux_safe_domain_id(101)
    assert not is_linux_safe_domain_id(102)
    assert not is_linux_safe_domain_id(150)
    assert not is_linux_safe_domain_id(214)
    assert is_linux_safe_domain_id(215)
    assert is_linux_safe_domain_id(232)

    def _make_robot(
        *, ros_domain_id: int, allow_ephemeral_domain_override: bool = False
    ) -> CanonicalRobot:
        return CanonicalRobot(
            robot_id="rob-01JABC",
            org_id="org-alpha",
            workspace_id="ws-sim",
            site_id="site-1",
            fleet_id="fleet-1",
            gateway_id="gw-1",
            adapter_id="adp-ros2",
            adapter_version="1.0.0",
            middleware=MiddlewareKind.ROS2_LYRICAL,
            vendor_metadata=VendorMetadata(oem="Clearpath", model="Husky", serial="SN-1"),
            ros_domain_id=ros_domain_id,
            allow_ephemeral_domain_override=allow_ephemeral_domain_override,
            telemetry_freshness_ms=40,
            active_health_ping_ok=True,
            estop_asserted="false",
            operational_envelope=OperationalEnvelope(
                max_linear_mps=1.5,
                max_angular_rps=1.2,
                mux_cmd_topic="/kb_teleop/cmd_vel",
                uses_sim_clock=True,
            ),
            capabilities=[_sample_capability()],
            provenance_timestamp=datetime.now(UTC),
        )

    ok_215 = _make_robot(ros_domain_id=215)
    assert ok_215.ros_domain_id == 215

    with pytest.raises(ValidationError, match="ephemeral port range"):
        _make_robot(ros_domain_id=150)

    overridden = _make_robot(ros_domain_id=150, allow_ephemeral_domain_override=True)
    assert overridden.ros_domain_id == 150


def test_truthful_capability_blocks_ghost_topics_and_stale_sensors() -> None:
    assert (
        compute_truthful_capability_status(
            topic_or_endpoint_present=True,
            active_health_ping_ok=False,
            freshness_ms=10,
            max_stale_ms=500,
        )
        == CapabilityStatus.UNAVAILABLE
    )
    assert (
        compute_truthful_capability_status(
            topic_or_endpoint_present=True,
            active_health_ping_ok=True,
            freshness_ms=700,
            max_stale_ms=500,
        )
        == CapabilityStatus.UNAVAILABLE
    )
    assert (
        compute_truthful_capability_status(
            topic_or_endpoint_present=True,
            active_health_ping_ok=True,
            freshness_ms=50,
            max_stale_ms=500,
        )
        == CapabilityStatus.AVAILABLE
    )


@pytest.mark.parametrize("raw_target", ["*", "/*", "/cmd_vel", "publish_any_topic", "/robot/*"])
def test_forbidden_wildcard_ros_bindings_rejected(raw_target: str) -> None:
    with pytest.raises(ValidationError):
        NativeROSBinding(
            interface_kind="ros2_action",
            target_name=raw_target,
            health_ping_service="/robotops/controller_health",
        )


def test_non_finite_floats_and_cyclic_mission_steps_rejected() -> None:
    with pytest.raises(ValidationError):
        OperationalEnvelope(max_linear_mps=math.nan, max_angular_rps=1.0)
    with pytest.raises(ValidationError):
        StepSpec(step_id="s1", capability_id="nav@1.0.0", idempotent=False, timeout_s=math.inf)

    with pytest.raises(ValidationError, match="Cycle detected"):
        MissionSpec(
            mission_id="msn-cycle",
            idempotency_key="idem-cycle-1",
            org_id="org-a",
            workspace_id="ws-sim",
            site_id="site-1",
            robot_id="rob-1",
            steps=[
                StepSpec(
                    step_id="s1",
                    depends_on=["s2"],
                    capability_id="nav@1.0.0",
                    idempotent=False,
                ),
                StepSpec(
                    step_id="s2",
                    depends_on=["s1"],
                    capability_id="nav@1.0.0",
                    idempotent=False,
                ),
            ],
        )


def test_approval_digest_and_policy_hash_chain() -> None:
    exp = datetime.now(UTC) + timedelta(minutes=5)
    d1 = compute_approval_digest(
        mission_payload={"x_m": 2.0, "y_m": 0.5},
        robot_id="rob-1",
        nonce="n-1234567890abcdef",
        expires_at=exp,
    )
    d2 = compute_approval_digest(
        mission_payload={"x_m": 2.1, "y_m": 0.5},
        robot_id="rob-1",
        nonce="n-1234567890abcdef",
        expires_at=exp,
    )
    assert d1 != d2 and len(d1) == 64

    entry = PolicyDecisionLog.create_chained(
        decision_id="decision-001",
        occurred_at=datetime.now(UTC),
        trace_id="trace-1",
        org_id="org-a",
        workspace_id="ws-sim",
        site_id="site-1",
        robot_id="rob-1",
        principal=PrincipalContext(
            type="ai_agent",
            id="agt-1",
            delegated_user_id="usr-1",
            role_scope="operator",
        ),
        action=PolicyActionRef(
            capability="nav.navigate_to_pose@1.0.0",
            mode="mission",
            risk_class=RiskClass.HIGH_RISK_ACTUATION,
        ),
        policy_version="v1.0.0",
        approval_digest_sha256=d1,
        checks=PolicyChecksSnapshot(
            rbac="ALLOW",
            tenant_isolation="ALLOW",
            sensor_freshness_ms=25,
            envelope="ALLOW",
            approval="VERIFIED",
        ),
        decision="ALLOW",
        prev_audit_sha256="0" * 64,
    )
    assert entry.verify_hash() is True


def test_json_ts_proto_roundtrip_export(tmp_path: Path) -> None:
    schemas_dir = tmp_path / "schemas"
    ts_file = tmp_path / "contracts.ts"
    written = export_json_schemas(schemas_dir)
    export_typescript_contracts(ts_file)
    assert len(written) == 12
    fsm_json = json.loads((schemas_dir / "MissionFSM.json").read_text())
    assert len(fsm_json["states"]) == 16
    ts_text = ts_file.read_text()
    assert ": any" not in ts_text and "MissionState" in ts_text

    # Verify proto enum aligns 1:1 with all 16 MissionState names
    proto_path = (
        Path(__file__).resolve().parents[2]
        / "packages"
        / "contracts"
        / "proto"
        / "robotops_adapter.proto"
    )
    proto_text = proto_path.read_text()
    for state in MissionState:
        assert re.search(rf"\b{state.value}\s*=", proto_text), f"Missing {state.value} in proto"
