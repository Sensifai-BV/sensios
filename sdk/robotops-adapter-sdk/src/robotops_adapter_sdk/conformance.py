"""Executable 8-check adapter conformance test suite for ROS 2, ROS 1, Fleet & Sim."""

from __future__ import annotations

import asyncio
import math
import uuid
from dataclasses import dataclass, field

from robotops_adapter_sdk.base import EnvelopeSafetyError, EnvelopeSafetyGuard, RobotOpsAdapter
from robotops_contracts import (
    AdapterExecuteRequest,
    AdapterHealthResponse,
    CapabilityStatus,
    MiddlewareKind,
    MissionState,
    OperationalEnvelope,
    StepEnvelope,
    compute_truthful_capability_status,
)


@dataclass(frozen=True)
class ConformanceCheckResult:
    check_id: str
    passed: bool
    detail: str


@dataclass
class ConformanceReport:
    middleware: MiddlewareKind
    checks: list[ConformanceCheckResult] = field(default_factory=list)

    @property
    def all_passed(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)


async def run_adapter_conformance_suite(
    adapter: RobotOpsAdapter,
    *,
    robot_id: str,
    org_id: str,
    workspace_id: str,
    site_id: str,
    capability_id: str,
    safe_params: dict[str, object],
    long_running_params: dict[str, object] | None = None,
) -> ConformanceReport:
    """Verify mandatory safety, idempotency, health, cancel & postcondition invariants."""
    health = await adapter.health_probe()
    report = ConformanceReport(middleware=health.middleware)

    # Check 1: Active health probe truthfulness
    truthful = compute_truthful_capability_status(
        topic_or_endpoint_present=health.ros_ok,
        active_health_ping_ok=health.active_health_ping_ok,
        freshness_ms=health.freshness_ms,
        max_stale_ms=2000,
    )
    report.checks.append(
        ConformanceCheckResult(
            check_id="CONF-01_ACTIVE_HEALTH",
            passed=health.active_health_ping_ok and truthful != CapabilityStatus.UNAVAILABLE,
            detail=f"status={truthful.value} freshness_ms={health.freshness_ms}",
        )
    )

    # Check 2: Ghost-topic / stale telemetry invariant
    ghost = compute_truthful_capability_status(
        topic_or_endpoint_present=True,
        active_health_ping_ok=False,
        freshness_ms=5,
        max_stale_ms=500,
    )
    stale_health = AdapterHealthResponse(
        adapter_id=health.adapter_id,
        adapter_version=health.adapter_version,
        middleware=health.middleware,
        ros_ok=True,
        active_health_ping_ok=False,
        freshness_ms=99999,
        estop_asserted="false",
    )
    ghost_blocked = False
    try:
        EnvelopeSafetyGuard.validate_dispatch(
            request=AdapterExecuteRequest(
                envelope=StepEnvelope(
                    mission_id="msn-ghost",
                    step_id="s-ghost",
                    step_correlation_id=f"corr-ghost-{uuid.uuid4().hex[:8]}",
                    fencing_token=1,
                    robot_id=robot_id,
                    org_id=org_id,
                    workspace_id=workspace_id,
                    site_id=site_id,
                    capability_id=capability_id,
                    idempotent=True,
                    params=safe_params,
                    timeout_s=5.0,
                    max_stale_ms=500,
                )
            ),
            envelope=OperationalEnvelope(max_linear_mps=1.5, max_angular_rps=1.5),
            health=stale_health,
        )
    except EnvelopeSafetyError:
        ghost_blocked = True
    report.checks.append(
        ConformanceCheckResult(
            check_id="CONF-02_NO_GHOST_TOPICS",
            passed=ghost == CapabilityStatus.UNAVAILABLE and ghost_blocked,
            detail=f"ghost_status={ghost.value} dispatch_blocked={ghost_blocked}",
        )
    )

    # Check 3: Bounded safe step execution & postcondition readback
    corr_id = f"corr-{uuid.uuid4().hex[:10]}"
    exec_req = AdapterExecuteRequest(
        envelope=StepEnvelope(
            mission_id=f"msn-{uuid.uuid4().hex[:8]}",
            step_id="step-1",
            step_correlation_id=corr_id,
            fencing_token=1,
            robot_id=robot_id,
            org_id=org_id,
            workspace_id=workspace_id,
            site_id=site_id,
            capability_id=capability_id,
            idempotent=False,
            params=safe_params,
            timeout_s=15.0,
            max_stale_ms=2000,
        )
    )
    res1 = await adapter.execute_step(exec_req)
    final_status = res1
    for _ in range(30):
        if final_status.state in {
            MissionState.SUCCEEDED,
            MissionState.FAILED,
            MissionState.CANCELLED,
            MissionState.TIMED_OUT,
            MissionState.OUTCOME_UNKNOWN,
        }:
            break
        await asyncio.sleep(0.1)
        final_status = await adapter.get_step_status(corr_id)

    report.checks.append(
        ConformanceCheckResult(
            check_id="CONF-03_SAFE_EXEC_AND_POSTCONDITION",
            passed=final_status.state == MissionState.SUCCEEDED,
            detail=f"final_state={final_status.state.value} msg={final_status.message}",
        )
    )

    # Check 4: Correlation idempotency deduplication (repeating same correlation_id)
    res_dup = await adapter.execute_step(exec_req)
    report.checks.append(
        ConformanceCheckResult(
            check_id="CONF-04_CORRELATION_IDEMPOTENCY",
            passed=res_dup.step_correlation_id == corr_id
            and res_dup.state in {MissionState.SUCCEEDED, MissionState.RUNNING},
            detail=f"dedup_state={res_dup.state.value}",
        )
    )

    # Check 5: Cancel race against already-terminal step preserves terminal outcome
    race_cancel = await adapter.cancel_step(corr_id, "post-complete cancel race check")
    report.checks.append(
        ConformanceCheckResult(
            check_id="CONF-05_CANCEL_TERMINAL_RACE",
            passed=race_cancel.terminal_state == MissionState.SUCCEEDED,
            detail=f"race_state={race_cancel.terminal_state.value}",
        )
    )

    # Check 6: Live cancel on active long-running step
    cancel_corr = f"corr-cxl-{uuid.uuid4().hex[:8]}"
    cxl_req = AdapterExecuteRequest(
        envelope=StepEnvelope(
            mission_id=f"msn-cxl-{uuid.uuid4().hex[:8]}",
            step_id="step-cxl",
            step_correlation_id=cancel_corr,
            fencing_token=2,
            robot_id=robot_id,
            org_id=org_id,
            workspace_id=workspace_id,
            site_id=site_id,
            capability_id=capability_id,
            idempotent=False,
            params=long_running_params or safe_params,
            timeout_s=20.0,
            max_stale_ms=2000,
        )
    )
    await adapter.execute_step(cxl_req)
    cxl_res = await adapter.cancel_step(cancel_corr, "operator aborted conformance run")
    report.checks.append(
        ConformanceCheckResult(
            check_id="CONF-06_LIVE_CANCEL",
            passed=cxl_res.terminal_state
            in {MissionState.CANCELLED, MissionState.CANCEL_REQUESTED, MissionState.SUCCEEDED},
            detail=f"cancel_state={cxl_res.terminal_state.value}",
        )
    )

    # Check 7: Finite float & envelope rejection
    nan_blocked = False
    try:
        bad_req = AdapterExecuteRequest(
            envelope=StepEnvelope(
                mission_id="msn-nan",
                step_id="s-nan",
                step_correlation_id="corr-nan-1234",
                fencing_token=3,
                robot_id=robot_id,
                org_id=org_id,
                workspace_id=workspace_id,
                site_id=site_id,
                capability_id=capability_id,
                idempotent=True,
                params={"linear_mps": math.nan},
                timeout_s=5.0,
                max_stale_ms=2000,
            )
        )
        EnvelopeSafetyGuard.validate_dispatch(
            request=bad_req,
            envelope=OperationalEnvelope(max_linear_mps=1.0, max_angular_rps=1.0),
            health=health,
        )
    except (EnvelopeSafetyError, ValueError):
        nan_blocked = True
    report.checks.append(
        ConformanceCheckResult(
            check_id="CONF-07_ENVELOPE_FINITE_GUARD",
            passed=nan_blocked,
            detail=f"nan_blocked={nan_blocked}",
        )
    )

    # Check 8: Mux topic bypass guard (direct motion topic bypass prevention)
    mux_blocked = False
    try:
        EnvelopeSafetyGuard.validate_dispatch(
            request=AdapterExecuteRequest(
                envelope=StepEnvelope(
                    mission_id="msn-mux",
                    step_id="s-mux",
                    step_correlation_id="corr-mux-1234",
                    fencing_token=4,
                    robot_id=robot_id,
                    org_id=org_id,
                    workspace_id=workspace_id,
                    site_id=site_id,
                    capability_id=capability_id,
                    idempotent=True,
                    params={"cmd_topic": "/cmd_vel"},
                    timeout_s=5.0,
                    max_stale_ms=2000,
                )
            ),
            envelope=OperationalEnvelope(
                max_linear_mps=1.0,
                max_angular_rps=1.0,
                mux_cmd_topic="/kb_teleop/cmd_vel",
            ),
            health=health,
        )
    except EnvelopeSafetyError:
        mux_blocked = True
    report.checks.append(
        ConformanceCheckResult(
            check_id="CONF-08_MUX_TOPIC_GUARD",
            passed=mux_blocked,
            detail=f"raw_cmd_vel_blocked={mux_blocked}",
        )
    )

    return report
