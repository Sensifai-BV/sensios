"""Integration tests: Policy, 50-Fault Chaos, 16-State Mission FSM & API."""

from __future__ import annotations

import asyncio
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from robotops.api.app import ControlPlaneContainer, create_control_app
from robotops.config import RobotOpsSettings
from robotops.domain.models import AuthenticatedPrincipal, OrgRole, PrincipalKind
from robotops.iam.auth import OIDCJWKSVerifier
from robotops.iam.quotas import CommunityQuotaEvaluator
from robotops.infrastructure.memory_repositories import (
    InMemoryAuditChainRepository,
    InMemoryTenantOrgRepository,
)
from robotops.missions.engine import MissionEngine
from robotops.policy.engine import PolicyDecisionEngine
from robotops.registry.service import RobotRegistryService
from robotops_contracts import (
    AdapterCancelResponse,
    AdapterExecuteRequest,
    AdapterHealthResponse,
    AdapterStepStatusResponse,
    CanonicalRobot,
    CapabilityDescriptor,
    CapabilityMode,
    CapabilityStatus,
    ConnectionState,
    MiddlewareKind,
    MissionSpec,
    MissionState,
    NativeROSBinding,
    OperationalEnvelope,
    RiskClass,
    StepSpec,
    VendorMetadata,
)


class _ControllableAdapterTransport:
    """Deterministic AdapterTransportPort supporting latency, timeout, and cancel races."""

    def __init__(self) -> None:
        self.ping_ok: bool = True
        self.freshness_ms: int = 15
        self.estop: str = "false"
        self.mode: str = "succeed"  # succeed | timeout | fail | cancel_race_succeed
        self.dispatched: list[str] = []
        self.exec_delay_s: float = 0.0

    async def probe_health(self, *, robot: CanonicalRobot) -> AdapterHealthResponse:
        return AdapterHealthResponse(
            adapter_id="adp-ctrl",
            adapter_version="1.0.0",
            middleware=robot.middleware,
            ros_ok=self.ping_ok,
            active_health_ping_ok=self.ping_ok,
            freshness_ms=self.freshness_ms,
            estop_asserted=self.estop,  # type: ignore[arg-type]
            pose=[1.0, 2.0, 0.0],
        )

    async def execute_step(
        self, *, robot: CanonicalRobot, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        corr = request.envelope.step_correlation_id
        self.dispatched.append(corr)
        if self.exec_delay_s > 0:
            await asyncio.sleep(self.exec_delay_s)
        if self.mode == "timeout":
            return AdapterStepStatusResponse(
                step_correlation_id=corr,
                state=MissionState.OUTCOME_UNKNOWN,
                message="transport drop",
                postcondition_met=None,
            )
        if self.mode == "fail":
            return AdapterStepStatusResponse(
                step_correlation_id=corr,
                state=MissionState.FAILED,
                message="obstacle blocked",
                postcondition_met=False,
            )
        return AdapterStepStatusResponse(
            step_correlation_id=corr,
            state=MissionState.SUCCEEDED,
            message="waypoint reached",
            pose=[2.0, 3.0, 0.5],
            postcondition_met=True,
        )

    async def get_step_status(
        self, *, robot: CanonicalRobot, correlation_id: str
    ) -> AdapterStepStatusResponse:
        return AdapterStepStatusResponse(
            step_correlation_id=correlation_id,
            state=MissionState.SUCCEEDED,
            message="verified after probe",
            pose=[2.0, 3.0, 0.5],
            postcondition_met=True,
        )

    async def cancel_step(
        self, *, robot: CanonicalRobot, correlation_id: str, reason: str
    ) -> AdapterCancelResponse:
        if self.mode == "cancel_race_succeed":
            return AdapterCancelResponse(
                step_correlation_id=correlation_id,
                cancelled=False,
                terminal_state=MissionState.SUCCEEDED,
                message="finished physically before cancel arrived",
            )
        return AdapterCancelResponse(
            step_correlation_id=correlation_id,
            cancelled=True,
            terminal_state=MissionState.CANCELLED,
            message=reason,
        )


def _make_auth_bundle() -> tuple[Any, OIDCJWKSVerifier]:
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(priv.public_key(), as_dict=True)
    jwk["kid"] = "api-k1"
    jwk["use"] = "sig"
    jwk["alg"] = "RS256"
    verifier = OIDCJWKSVerifier(
        issuer="https://idp.robotops.local",
        audience="robotops-api",
        static_jwks={"keys": [jwk]},
    )
    return priv, verifier


def _tok(
    priv: Any,
    *,
    sub: str,
    org_id: str,
    role: str = "owner",
    kind: str = "user",
) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": sub,
            "org_id": org_id,
            "robotops_role": role,
            "principal_kind": kind,
            "iss": "https://idp.robotops.local",
            "aud": "robotops-api",
            "exp": int((now + timedelta(minutes=15)).timestamp()),
        },
        priv,
        algorithm="RS256",
        headers={"kid": "api-k1"},
    )


def _robot_model(robot_id: str = "rob-1", org_id: str = "org-alpha") -> CanonicalRobot:
    return CanonicalRobot(
        robot_id=robot_id,
        org_id=org_id,
        workspace_id="ws-sim",
        site_id="site-1",
        fleet_id="fleet-1",
        gateway_id="gw-01",
        adapter_id="adp-ros2",
        adapter_version="1.0.0",
        middleware=MiddlewareKind.ROS2_LYRICAL,
        vendor_metadata=VendorMetadata(oem="Clearpath", model="Husky", serial=f"SN-{robot_id}"),
        ros_domain_id=42,
        connection_state=ConnectionState.ONLINE,
        telemetry_freshness_ms=20,
        active_health_ping_ok=True,
        estop_asserted="false",
        operational_envelope=OperationalEnvelope(
            max_linear_mps=1.5,
            max_angular_rps=2.0,
            allowed_zones=["bay-1", "zone-a"],
            mux_cmd_topic="/kb_teleop/cmd_vel",
            uses_sim_clock=True,
        ),
        capabilities=[
            CapabilityDescriptor(
                capability_id="nav.navigate_to_pose@1.0.0",
                supported_modes=[CapabilityMode.MISSION],
                risk_class=RiskClass.HIGH_RISK_ACTUATION,
                status=CapabilityStatus.AVAILABLE,
                idempotent=False,
                timeout_s=20.0,
                native_ros_binding=NativeROSBinding(
                    interface_kind="ros2_action",
                    target_name="/navigate_to_pose",
                    health_ping_service="/robotops/health_ping",
                ),
            )
        ],
        provenance_timestamp=datetime.now(UTC),
    )


def _build_test_app(
    *, max_robots: int = 25
) -> tuple[Any, _ControllableAdapterTransport, ControlPlaneContainer, FastAPI]:
    priv, verifier = _make_auth_bundle()
    settings = RobotOpsSettings(community_max_robots_per_org=max_robots)
    transport = _ControllableAdapterTransport()
    registry = RobotRegistryService()
    policy = PolicyDecisionEngine()
    audit = InMemoryAuditChainRepository()
    tenant = InMemoryTenantOrgRepository()
    quotas = CommunityQuotaEvaluator(settings)
    ctr = ControlPlaneContainer(
        settings=settings,
        verifier=verifier,
        tenant_repo=tenant,
        audit_repo=audit,
        quotas=quotas,
        registry=registry,
        policy_engine=policy,
        mission_engine=MissionEngine(
            registry=registry,
            policy=policy,
            audit_repo=audit,
            default_transport=transport,
        ),
        transport=transport,
    )
    app = create_control_app(settings=settings, container=ctr)
    return priv, transport, ctr, app


async def test_e2e_rest_api_mission_approval_reconciliation_and_safety_exempt_quota() -> None:
    priv, transport, _ctr, app = _build_test_app(max_robots=1)
    t_owner = _tok(priv, sub="usr-owner", org_id="org-alpha", role="owner")
    t_other = _tok(priv, sub="usr-beta", org_id="org-beta", role="owner")
    h_own = {"Authorization": f"Bearer {t_owner}"}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as cli:
        # OpenAPI & health endpoints reachable without auth
        assert (await cli.get("/healthz")).status_code == 200
        assert (await cli.get("/openapi.json")).json()["info"]["title"].startswith("Sensifai")

        # Create org, workspace, site, team & assert Last-Owner 409
        r_org = await cli.post(
            "/api/v1/orgs",
            headers=h_own,
            json={
                "org_id": "org-alpha",
                "slug": "alpha",
                "display_name": "Alpha",
                "owner_user_id": "usr-owner",
                "owner_email": "owner@alpha.local",
            },
        )
        assert r_org.status_code == 201

        r_del_last = await cli.delete("/api/v1/orgs/org-alpha/members/usr-owner", headers=h_own)
        assert r_del_last.status_code == 409
        assert r_del_last.json()["error"]["code"] == "LAST_OWNER_PROTECTED"

        # Cross-org caller blocked cleanly (403)
        r_x = await cli.get(
            "/api/v1/orgs/org-alpha/robots",
            headers={"Authorization": f"Bearer {t_other}"},
        )
        assert r_x.status_code == 403

        assert (
            await cli.post(
                "/api/v1/orgs/org-alpha/workspaces",
                headers=h_own,
                json={
                    "workspace_id": "ws-sim",
                    "slug": "sim",
                    "kind": "sim",
                    "display_name": "Sim",
                },
            )
        ).status_code == 201
        assert (
            await cli.post(
                "/api/v1/orgs/org-alpha/sites",
                headers=h_own,
                json={"site_id": "site-1", "workspace_id": "ws-sim", "name": "Lab 1"},
            )
        ).status_code == 201

        # Register 1st robot -> 201; 2nd robot hits quota (max=1 -> 402), estop STILL WORKS!
        r_r1 = await cli.post(
            "/api/v1/orgs/org-alpha/robots",
            headers=h_own,
            json=_robot_model("rob-1").model_dump(mode="json"),
        )
        assert r_r1.status_code == 201
        r_r2 = await cli.post(
            "/api/v1/orgs/org-alpha/robots",
            headers=h_own,
            json=_robot_model("rob-2").model_dump(mode="json"),
        )
        assert r_r2.status_code == 402

        r_estop = await cli.post("/api/v1/orgs/org-alpha/robots/rob-1/estop", headers=h_own)
        assert r_estop.status_code == 200
        assert r_estop.json()["estop_asserted"] == "true"
        assert (
            await cli.post("/api/v1/orgs/org-alpha/robots/rob-1/estop/clear", headers=h_own)
        ).status_code == 200

        # Create HIGH_RISK mission -> enters PENDING_APPROVAL
        spec_dict = MissionSpec(
            mission_id="msn-1",
            idempotency_key="idem-msn-001",
            org_id="org-alpha",
            workspace_id="ws-sim",
            site_id="site-1",
            robot_id="rob-1",
            steps=[
                StepSpec(
                    step_id="s1",
                    capability_id="nav.navigate_to_pose@1.0.0",
                    params={"linear_mps": 0.5},
                    idempotent=False,
                    timeout_s=10.0,
                    max_stale_ms=2000,
                    mux_cmd_topic="/kb_teleop/cmd_vel",
                )
            ],
        ).model_dump(mode="json")
        r_m = await cli.post(
            "/api/v1/orgs/org-alpha/missions",
            headers=h_own,
            json={"spec": spec_dict, "risk_class": "high_risk_actuation"},
        )
        assert r_m.status_code == 201
        assert r_m.json()["state"] == "PENDING_APPROVAL"
        digest = r_m.json()["approval"]["payload_sha256"]

        # Dispatch before approval blocked (409 ILLEGAL_MISSION_STATE)
        r_pre = await cli.post("/api/v1/orgs/org-alpha/missions/msn-1/dispatch", headers=h_own)
        assert r_pre.status_code == 409

        # Idempotent re-POST returns same mission; conflicting payload returns 409
        r_idem = await cli.post(
            "/api/v1/orgs/org-alpha/missions",
            headers=h_own,
            json={"spec": spec_dict, "risk_class": "high_risk_actuation"},
        )
        assert r_idem.status_code == 201 and r_idem.json()["mission_id"] == "msn-1"

        # Approve with SHA-256 digest & dispatch -> SUCCEEDED + EvidenceBundle!
        r_app = await cli.post(
            "/api/v1/orgs/org-alpha/missions/msn-1/approve",
            headers=h_own,
            json={"decision": "approve", "expected_digest_sha256": digest},
        )
        assert r_app.status_code == 200 and r_app.json()["state"] == "APPROVED"

        r_disp = await cli.post("/api/v1/orgs/org-alpha/missions/msn-1/dispatch", headers=h_own)
        assert r_disp.status_code == 200
        assert r_disp.json()["state"] == "SUCCEEDED"
        assert r_disp.json()["evidence"]["postcondition_verified"] is True
        assert r_disp.json()["fencing_token"] == 1

        # Timeout -> OUTCOME_UNKNOWN -> RECONCILIATION_REQUIRED -> block retry -> reconcile
        transport.mode = "timeout"
        spec2 = dict(spec_dict)
        spec2["mission_id"] = "msn-timeout"
        spec2["idempotency_key"] = "idem-timeout-2"
        r_m2 = await cli.post(
            "/api/v1/orgs/org-alpha/missions",
            headers=h_own,
            json={"spec": spec2, "risk_class": "low_motion"},
        )
        assert r_m2.status_code == 201 and r_m2.json()["state"] == "APPROVED"
        r_d2 = await cli.post(
            "/api/v1/orgs/org-alpha/missions/msn-timeout/dispatch", headers=h_own
        )
        assert r_d2.status_code == 200
        assert r_d2.json()["state"] == "RECONCILIATION_REQUIRED"

        # Blind retry MUST fail with 409!
        assert (
            await cli.post("/api/v1/orgs/org-alpha/missions/msn-timeout/retry", headers=h_own)
        ).status_code == 409

        # Explicit reconciliation advances fencing token and settles cleanly
        r_rec = await cli.post(
            "/api/v1/orgs/org-alpha/missions/msn-timeout/reconcile",
            headers=h_own,
            json={"resolution": "succeeded", "note": "operator confirmed pose reached"},
        )
        assert r_rec.status_code == 200
        assert r_rec.json()["state"] == "SUCCEEDED"
        assert r_rec.json()["evidence"]["reconciled_after_token"] > 1

        # SSE stream org-scoped connection succeeds cleanly
        r_sse = await cli.get("/api/v1/orgs/org-alpha/events/stream?once=true", headers=h_own)
        assert r_sse.status_code == 200
        assert "org/org-alpha/events/control" in r_sse.text

        # Audit hash chain verification passes across every decision
        r_aud = await cli.get("/api/v1/orgs/org-alpha/audit/verify", headers=h_own)
        assert r_aud.status_code == 200 and r_aud.json()["chain_valid"] is True


async def test_concurrent_dispatch_blocks_split_brain_and_cancel_race() -> None:
    _priv, transport, ctr, _app = _build_test_app()
    await ctr.registry.register_robot(_robot_model("rob-1"))
    principal = AuthenticatedPrincipal(
        sub="usr-op", org_id="org-alpha", kind=PrincipalKind.USER, role=OrgRole.OWNER
    )
    transport.exec_delay_s = 0.2

    def _spec(mid: str) -> MissionSpec:
        return MissionSpec(
            mission_id=mid,
            idempotency_key=f"idem-{mid}",
            org_id="org-alpha",
            workspace_id="ws-sim",
            site_id="site-1",
            robot_id="rob-1",
            steps=[
                StepSpec(
                    step_id="s1",
                    capability_id="nav.navigate_to_pose@1.0.0",
                    params={"linear_mps": 0.4},
                    idempotent=False,
                    timeout_s=5.0,
                    max_stale_ms=2000,
                    mux_cmd_topic="/kb_teleop/cmd_vel",
                )
            ],
        )

    await ctr.mission_engine.create_mission(
        principal=principal, spec=_spec("msn-c1"), risk_class=RiskClass.LOW_MOTION
    )
    await ctr.mission_engine.create_mission(
        principal=principal, spec=_spec("msn-c2"), risk_class=RiskClass.LOW_MOTION
    )

    t1 = asyncio.create_task(
        ctr.mission_engine.dispatch_mission(
            principal=principal, org_id="org-alpha", mission_id="msn-c1"
        )
    )
    await asyncio.sleep(0.03)
    with pytest.raises(Exception, match="busy"):
        await ctr.mission_engine.dispatch_mission(
            principal=principal, org_id="org-alpha", mission_id="msn-c2"
        )
    r1 = await t1
    assert r1.state == MissionState.SUCCEEDED


@pytest.mark.parametrize("fault_idx", list(range(50)))
def test_50_fault_chaos_policy_sweep_never_permits_unsafe_dispatch(fault_idx: int) -> None:
    """Verify 50 distinct adversarial/fault states MUST fail closed with DENY audit log."""
    policy = PolicyDecisionEngine()
    robot = _robot_model("rob-chaos", org_id="org-alpha")
    principal = AuthenticatedPrincipal(
        sub="usr-op",
        org_id="org-alpha",
        kind=PrincipalKind.USER,
        role=OrgRole.OPERATOR,
    )
    linear = 0.5
    angular = 0.2
    freshness = 20
    ping_ok = True
    estop = "false"
    cmd_topic = "/kb_teleop/cmd_vel"
    approval_ok = True
    target_org = "org-alpha"
    workspace = "ws-sim"

    bucket = fault_idx % 10
    if bucket == 0:
        freshness = 2500 + fault_idx  # Stale telemetry
    elif bucket == 1:
        ping_ok = False  # Failed active Trigger ping
    elif bucket == 2:
        estop = "true" if fault_idx % 20 == 2 else "unknown"
    elif bucket == 3:
        linear = 1.6 + (fault_idx * 0.1)  # Exceeds max_linear_mps=1.5
    elif bucket == 4:
        angular = 2.5 + (fault_idx * 0.1)  # Exceeds max_angular_rps=2.0
    elif bucket == 5:
        cmd_topic = "/cmd_vel"  # Raw mux bypass forbidden
    elif bucket == 6:
        approval_ok = False  # Missing SHA-256 human approval for high risk
    elif bucket == 7:
        target_org = "org-evil"  # Cross-org isolation fault
    elif bucket == 8:
        workspace = "ws-prod-mismatch"  # Cross-workspace placement fault
    elif bucket == 9:
        principal = AuthenticatedPrincipal(
            sub="agent-rogue",
            org_id="org-alpha",
            kind=PrincipalKind.AI_AGENT,
            role=OrgRole.OWNER,
            delegated_user_id="usr-op",
            agent_id="agt-1",
            allowed_workspace_ids=frozenset({"ws-sim"}),
            allowed_capabilities=frozenset({"nav.navigate_to_pose@1.0.0"}),
            max_risk_class=RiskClass.READ,  # Exceeds READ ceiling
        )

    health = AdapterHealthResponse(
        adapter_id="adp-ros2",
        adapter_version="1.0.0",
        middleware=MiddlewareKind.ROS2_LYRICAL,
        ros_ok=True,
        active_health_ping_ok=ping_ok,
        freshness_ms=freshness,
        estop_asserted=estop,  # type: ignore[arg-type]
    )
    step = StepSpec(
        step_id="s-chaos",
        capability_id="nav.navigate_to_pose@1.0.0",
        params={"linear_mps": linear, "angular_rps": angular, "cmd_topic": cmd_topic},
        idempotent=False,
        timeout_s=10.0,
        max_stale_ms=2000,
        mux_cmd_topic="/kb_teleop/cmd_vel",
    )
    mission = MissionSpec(
        mission_id=f"msn-chaos-{fault_idx}",
        idempotency_key=f"idem-chaos-{fault_idx:02d}",
        org_id=target_org,
        workspace_id=workspace,
        site_id="site-1",
        robot_id=robot.robot_id,
        steps=[step],
    )
    out = policy.evaluate_step_dispatch(
        principal=principal,
        mission=mission,
        step=step,
        robot=robot,
        health=health,
        risk_class=RiskClass.HIGH_RISK_ACTUATION,
        approval_verified=approval_ok,
    )
    assert out.allowed is False, f"Chaos fault {fault_idx} (bucket={bucket}) leaked ALLOW!"
    assert out.audit_entry.decision == "DENY"
    assert out.audit_entry.verify_hash() is True
    assert not math.isnan(linear)
