"""Explicit opt-in local dev / E2E sandbox seeder & loopback test token helper."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import APIRouter

from robotops.api.app import (
    ControlPlaneContainer,
    _load_enterprise_components,
    create_control_app,
    wire_identity_and_billing,
)
from robotops.config import RobotOpsSettings
from robotops.domain.models import (
    AuthenticatedPrincipal,
    OrganizationRecord,
    OrgMembershipRecord,
    OrgRole,
    PrincipalKind,
    SiteRecord,
    TeamRecord,
    WorkspaceKind,
    WorkspaceRecord,
)
from robotops.iam.auth import OIDCJWKSVerifier
from robotops.iam.quotas import CommunityQuotaEvaluator
from robotops.infrastructure.memory_operational_repos import (
    InMemoryEnterpriseOpsStore,
    InMemoryMissionOpsStore,
    InMemoryRobotRegistryStore,
)
from robotops.infrastructure.memory_repositories import (
    InMemoryAuditChainRepository,
    InMemoryTenantOrgRepository,
)
from robotops.missions.engine import MissionEngine, RoutingAdapterTransport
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
from robotops_telemetry import OrgIsolatedObjectArchive


class SandboxAdapterTransport:
    """Route adapter_url / gw-e2e-* Edge robots via real transport; fallback in-process."""

    def __init__(self, real_transport: RoutingAdapterTransport | None = None) -> None:
        self._real = real_transport

    async def _use_real(self, robot: CanonicalRobot) -> bool:
        if self._real is None:
            return False
        if robot.gateway_id and robot.gateway_id.startswith("gw-e2e-"):
            return True
        url = await self._real._direct_url(robot)
        return bool(url)

    async def probe_health(self, *, robot: CanonicalRobot) -> AdapterHealthResponse:
        if await self._use_real(robot):
            assert self._real is not None
            return await self._real.probe_health(robot=robot)
        if robot.robot_id == "rob-noetic-03":
            return AdapterHealthResponse(
                adapter_id=robot.adapter_id,
                adapter_version=robot.adapter_version,
                middleware=robot.middleware,
                ros_ok=False,
                active_health_ping_ok=False,
                freshness_ms=3400,
                estop_asserted=robot.estop_asserted,
            )
        return AdapterHealthResponse(
            adapter_id=robot.adapter_id,
            adapter_version=robot.adapter_version,
            middleware=robot.middleware,
            ros_ok=True,
            active_health_ping_ok=True,
            freshness_ms=25,
            estop_asserted=robot.estop_asserted,
            pose=[1.2, 0.4, 0.0],
        )

    async def execute_step(
        self, *, robot: CanonicalRobot, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        if await self._use_real(robot):
            assert self._real is not None
            return await self._real.execute_step(robot=robot, request=request)
        return AdapterStepStatusResponse(
            step_correlation_id=request.envelope.step_correlation_id,
            state=MissionState.SUCCEEDED,
            message=f"Executed on {robot.middleware.value} sandbox",
            pose=[2.5, 1.0, 0.0],
            postcondition_met=True,
        )

    async def get_step_status(
        self, *, robot: CanonicalRobot, correlation_id: str
    ) -> AdapterStepStatusResponse:
        if await self._use_real(robot):
            assert self._real is not None
            return await self._real.get_step_status(robot=robot, correlation_id=correlation_id)
        return AdapterStepStatusResponse(
            step_correlation_id=correlation_id,
            state=MissionState.SUCCEEDED,
            message="Sandbox verified",
            postcondition_met=True,
        )

    async def cancel_step(
        self, *, robot: CanonicalRobot, correlation_id: str, reason: str
    ) -> AdapterCancelResponse:
        if await self._use_real(robot):
            assert self._real is not None
            return await self._real.cancel_step(
                robot=robot, correlation_id=correlation_id, reason=reason
            )
        return AdapterCancelResponse(
            step_correlation_id=correlation_id,
            cancelled=True,
            terminal_state=MissionState.CANCELLED,
            message=reason,
        )


async def create_seeded_sandbox_app() -> Any:
    """Create FastAPI app seeded for dev/Playwright UI tests (explicit sandbox only)."""
    env_cfg = RobotOpsSettings()
    if env_cfg.environment == "production":
        raise RuntimeError("--sandbox-seed is strictly forbidden in production environment")

    import tempfile
    from pathlib import Path

    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(priv.public_key(), as_dict=True)
    jwk["kid"] = "sandbox-k1"
    jwk["use"] = "sig"
    jwk["alg"] = "RS256"

    spool_dir = Path(tempfile.mkdtemp(prefix="robotops-sandbox-"))
    # Keep the deployment, sign-in and marketplace settings from the environment so the sandbox
    # can stand in for any edition (community, self-hosted or Sensifai-hosted enterprise).
    settings = env_cfg.model_copy(
        update={
            "environment": "dev",
            "use_in_memory_repos": True,
            "allow_insecure_local_dev_tokens": True,
            "telemetry_spool_dir": str(spool_dir),
        }
    )
    settings.validate_deployment()
    verifier = OIDCJWKSVerifier(
        issuer="https://sandbox.robotops.local",
        audience="robotops-api",
        static_jwks={"keys": [jwk]},
    )
    registry = RobotRegistryService(InMemoryRobotRegistryStore())
    policy = PolicyDecisionEngine()
    audit_repo = InMemoryAuditChainRepository()
    tenant_repo = InMemoryTenantOrgRepository()
    mission_store = InMemoryMissionOpsStore()
    archive = OrgIsolatedObjectArchive(posix_root=spool_dir / "objects")
    quotas = CommunityQuotaEvaluator(settings)
    real_transport = RoutingAdapterTransport(registry=registry, mission_store=mission_store)
    transport = SandboxAdapterTransport(real_transport=real_transport)
    billing_port = None
    license_port = None
    scim_dir = None
    if settings.edition == "enterprise":
        billing_port, license_port, scim_dir = _load_enterprise_components(settings, policy)
    engine = MissionEngine(
        registry=registry,
        policy=policy,
        audit_repo=audit_repo,
        store=mission_store,
        default_transport=transport,
        telemetry_archive=archive,
        telemetry_spool_dir=spool_dir,
    )
    ctr = ControlPlaneContainer(
        settings=settings,
        verifier=verifier,
        tenant_repo=tenant_repo,
        audit_repo=audit_repo,
        quotas=quotas,
        registry=registry,
        policy_engine=policy,
        mission_engine=engine,
        transport=transport,
        billing_port=billing_port,
        license_port=license_port,
        mission_store=mission_store,
        enterprise_store=InMemoryEnterpriseOpsStore(),
        telemetry_archive=archive,
        scim_directory=scim_dir,
    )
    engine._event_sink = ctr.publish_event
    wire_identity_and_billing(ctr)

    # Seed Alpha Org, workspaces, sites, teams & multi-middleware fleet
    await tenant_repo.create_organization(
        org=OrganizationRecord(
            org_id="org-alpha",
            slug="alpha-robotics",
            display_name="Alpha Robotics GmbH",
            edition=settings.edition,
        ),
        owner=OrgMembershipRecord(
            org_id="org-alpha",
            user_id="usr-owner",
            email="owner@alpha-robotics.local",
            role=OrgRole.OWNER,
        ),
    )
    await tenant_repo.add_org_member(
        member=OrgMembershipRecord(
            org_id="org-alpha",
            user_id="usr-operator",
            email="ops@alpha-robotics.local",
            role=OrgRole.OPERATOR,
        )
    )
    await tenant_repo.add_org_member(
        member=OrgMembershipRecord(
            org_id="org-alpha",
            user_id="usr-reviewer",
            email="reviewer@alpha-robotics.local",
            role=OrgRole.REVIEWER,
        )
    )
    await tenant_repo.add_org_member(
        member=OrgMembershipRecord(
            org_id="org-alpha",
            user_id="usr-viewer",
            email="viewer@alpha-robotics.local",
            role=OrgRole.VIEWER,
        )
    )
    await tenant_repo.create_workspace(
        workspace=WorkspaceRecord(
            workspace_id="ws-sim",
            org_id="org-alpha",
            slug="sim",
            kind=WorkspaceKind.SIM,
            display_name="Simulation Digital Twin",
        )
    )
    await tenant_repo.create_workspace(
        workspace=WorkspaceRecord(
            workspace_id="ws-prod",
            org_id="org-alpha",
            slug="prod",
            kind=WorkspaceKind.PROD,
            display_name="Munich Factory Floor",
        )
    )
    await tenant_repo.create_site(
        site=SiteRecord(
            site_id="site-munich-1",
            org_id="org-alpha",
            workspace_id="ws-sim",
            name="Munich Validation Arena",
        )
    )
    await tenant_repo.create_team(
        team=TeamRecord(
            team_id="team-fleet",
            org_id="org-alpha",
            name="Fleet Reliability Team",
            description="Maintains ROS 2 Lyrical, Jazzy & Noetic mobile manipulators",
        )
    )

    robots = [
        ("rob-lyrical-01", MiddlewareKind.ROS2_LYRICAL, "Clearpath", "Husky-Lyrical", 42, 22, True),
        ("rob-jazzy-02", MiddlewareKind.ROS2_JAZZY, "PAL", "TIAGo-Jazzy", 43, 18, True),
        ("rob-noetic-03", MiddlewareKind.ROS1_NOETIC, "Unitree", "Frasky-Noetic", 44, 3400, False),
        ("rob-vda-04", MiddlewareKind.VDA5050_V3, "KUKA", "KMP-1500", 215, 35, True),
    ]
    for rid, mw, oem, model, dom, fresh, ping in robots:
        await registry.register_robot(
            CanonicalRobot(
                robot_id=rid,
                org_id="org-alpha",
                workspace_id="ws-sim",
                site_id="site-munich-1",
                fleet_id="fleet-1",
                gateway_id="gw-munich-01",
                adapter_id=f"adp-{mw.value}",
                adapter_version="1.0.0",
                middleware=mw,
                vendor_metadata=VendorMetadata(oem=oem, model=model, serial=f"SN-{rid}"),
                ros_domain_id=dom,
                connection_state=(
                    ConnectionState.ONLINE if ping else ConnectionState.DEGRADED
                ),
                telemetry_freshness_ms=fresh,
                active_health_ping_ok=ping,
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
                        supported_modes=[CapabilityMode.MISSION, CapabilityMode.SIMULATE],
                        risk_class=RiskClass.HIGH_RISK_ACTUATION,
                        status=(
                            CapabilityStatus.AVAILABLE
                            if ping and fresh <= 2000
                            else CapabilityStatus.UNAVAILABLE
                        ),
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
        )

    owner_principal = AuthenticatedPrincipal(
        sub="usr-owner", org_id="org-alpha", kind=PrincipalKind.USER, role=OrgRole.OWNER
    )
    await engine.create_mission(
        principal=owner_principal,
        spec=MissionSpec(
            mission_id="msn-demo-pending",
            idempotency_key="idem-demo-pending-1",
            org_id="org-alpha",
            workspace_id="ws-sim",
            site_id="site-munich-1",
            robot_id="rob-lyrical-01",
            steps=[
                StepSpec(
                    step_id="s1",
                    capability_id="nav.navigate_to_pose@1.0.0",
                    params={"x_m": 2.4, "y_m": 1.2, "linear_mps": 0.6},
                    idempotent=False,
                    mux_cmd_topic="/kb_teleop/cmd_vel",
                )
            ],
        ),
        risk_class=RiskClass.HIGH_RISK_ACTUATION,
    )

    await registry.record_gateway_sync(
        org_id="org-alpha",
        site_id="site-munich-1",
        gateway_id="gw-munich-01",
        spiffe_uri="spiffe://robotops.sensifai/org/org-alpha/site/site-munich-1/gw/gw-munich-01",
        events_count=4,
    )

    sandbox_router = APIRouter()

    @sandbox_router.get("/api/v1/dev/sandbox-token")
    async def issue_sandbox_token(
        role: str = "owner", org_id: str = "org-alpha"
    ) -> dict[str, str]:
        now = datetime.now(UTC)
        sub_map = {
            "owner": "usr-owner",
            "operator": "usr-operator",
            "reviewer": "usr-reviewer",
            "viewer": "usr-viewer",
        }
        email_map = {
            "owner": "owner@alpha-robotics.local",
            "operator": "ops@alpha-robotics.local",
            "reviewer": "reviewer@alpha-robotics.local",
            "viewer": "viewer@alpha-robotics.local",
        }
        clean_role = role if role in sub_map else "viewer"
        tok = jwt.encode(
            {
                "sub": sub_map[clean_role],
                "org_id": org_id,
                "robotops_role": clean_role,
                "email": email_map[clean_role],
                "iss": "https://sandbox.robotops.local",
                "aud": "robotops-api",
                "exp": int((now + timedelta(hours=4)).timestamp()),
            },
            priv,
            algorithm="RS256",
            headers={"kid": "sandbox-k1"},
        )
        return {"access_token": tok, "org_id": org_id, "workspace_id": "ws-sim"}

    if ctr.hosted is not None:
        # Hosted stand-in: the seeded owner pays for the seeded organization.
        await ctr.hosted.ensure_profile(org_id="org-alpha", payer_logto_id="usr-owner")
    return create_control_app(settings=settings, container=ctr, extra_routers=[sandbox_router])
