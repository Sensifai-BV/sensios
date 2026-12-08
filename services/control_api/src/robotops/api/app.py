"""FastAPI Control Plane Application (REST/OpenAPI + SSE + PG 17 RLS + Hexagonal Ports)."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from robotops.api.browser_auth import (
    SessionCookies,
    create_browser_auth_router,
    principal_from_session,
)
from robotops.config import RobotOpsSettings
from robotops.domain.errors import (
    AuthenticationError,
    BillingGraceError,
    ConflictError,
    EditionRequiredError,
    PermissionDeniedError,
    RobotOpsError,
)
from robotops.domain.models import (
    AgentPrincipalRecord,
    AuthenticatedPrincipal,
    OrganizationRecord,
    OrgMembershipRecord,
    OrgRole,
    Permission,
    PrincipalKind,
    SiteRecord,
    TeamMembershipRecord,
    TeamRecord,
    WorkspaceKind,
    WorkspaceRecord,
)
from robotops.iam.auth import OIDCJWKSVerifier
from robotops.iam.browser_login import OIDCBrowserLogin
from robotops.iam.isolation import (
    assert_api_org_match,
    namespaced_sse_channel,
    verify_spiffe_mtls_org,
)
from robotops.iam.quotas import SAFETY_EXEMPT_ACTIONS, CommunityQuotaEvaluator
from robotops.iam.rbac import require_permission
from robotops.infrastructure.db import (
    assert_runtime_role_not_bypass_rls,
    create_app_engine,
    create_session_factory,
)
from robotops.infrastructure.memory_identity_store import (
    InMemoryIdentityStore,
    invitation_user_id,
)
from robotops.infrastructure.memory_operational_repos import (
    InMemoryEnterpriseOpsStore,
    InMemoryMissionOpsStore,
    InMemoryRobotRegistryStore,
)
from robotops.infrastructure.memory_repositories import (
    InMemoryAuditChainRepository,
    InMemoryTenantOrgRepository,
)
from robotops.infrastructure.pg_identity_store import PgIdentityStore
from robotops.infrastructure.pg_operational_repos import (
    PgEnterpriseOpsStore,
    PgMissionOpsStore,
    PgRobotRegistryStore,
)
from robotops.infrastructure.pg_repositories import (
    PgAuditChainRepository,
    PgTenantOrgRepository,
)
from robotops.marketplace import HostedSubscriptions
from robotops.missions.engine import MissionEngine, RoutingAdapterTransport
from robotops.policy.engine import PolicyDecisionEngine
from robotops.ports.interfaces import (
    AdapterTransportPort,
    AuditChainPort,
    BillingPort,
    EnterpriseOpsStorePort,
    IdentityStorePort,
    IdentityVerifierPort,
    MissionOpsStorePort,
    OfflineLicensePort,
    TenantOrgRepositoryPort,
)
from robotops.registry.service import RobotRegistryService
from robotops_contracts import (
    CONTRACT_VERSION,
    AdapterHealthResponse,
    AdapterStepStatusResponse,
    CanonicalRobot,
    MissionSpec,
    RiskClass,
)
from robotops_sim import SimScenarioSpec, UnsafeModelWeightError, run_kinematics_scenario
from robotops_sim.weights import validate_safetensors_artifact
from robotops_telemetry import (
    OrgIsolatedObjectArchive,
    S3SigV4Config,
    read_mcap_messages,
    record_telemetry_mcap,
)


class CreateOrgBody(BaseModel):
    org_id: str
    slug: str
    display_name: str
    owner_user_id: str
    owner_email: str


class CreateWorkspaceBody(BaseModel):
    workspace_id: str
    slug: str
    kind: WorkspaceKind
    display_name: str


class CreateSiteBody(BaseModel):
    site_id: str
    workspace_id: str
    name: str
    timezone: str = "UTC"


class CreateTeamBody(BaseModel):
    team_id: str
    name: str
    description: str = ""


class AddMemberBody(BaseModel):
    # Omit user_id (or set invite=true) to invite by email: the invitation is bound to whoever
    # signs in with that provider-verified email address.
    user_id: str | None = None
    email: str
    invite: bool = False
    role: OrgRole


class UpdateMemberRoleBody(BaseModel):
    role: OrgRole


class AddTeamMemberBody(BaseModel):
    user_id: str


class RegisterAgentBody(BaseModel):
    agent_id: str
    delegated_user_id: str
    display_name: str
    role_scope: OrgRole = OrgRole.OPERATOR
    allowed_workspace_ids: list[str] = Field(default_factory=list)
    allowed_site_ids: list[str] = Field(default_factory=list)
    allowed_capabilities: list[str] = Field(default_factory=list)
    max_risk_class: RiskClass = RiskClass.LOW_MOTION


class SetAdapterEndpointBody(BaseModel):
    adapter_url: str = Field(min_length=7, max_length=256)


class CreateMissionBody(BaseModel):
    spec: MissionSpec
    risk_class: RiskClass = RiskClass.HIGH_RISK_ACTUATION
    require_four_eyes: bool = False


class ApprovalDecisionBody(BaseModel):
    decision: Literal["approve", "reject"]
    expected_digest_sha256: str | None = None


class CancelBody(BaseModel):
    reason: str = Field(min_length=1, max_length=256)


class ReconcileBody(BaseModel):
    resolution: Literal["succeeded", "failed", "cancelled"]
    note: str = Field(min_length=1, max_length=512)


class EdgeSyncBody(BaseModel):
    gateway_id: str
    org_id: str
    site_id: str
    events: list[dict[str, Any]] = Field(default_factory=list)


class RecordTelemetryBody(BaseModel):
    workspace_id: str
    site_id: str
    robot_id: str
    mission_id: str | None = None
    topic: str = "/robotops/telemetry"
    records: list[dict[str, Any]] = Field(min_length=1)


class RunSimScenarioBody(BaseModel):
    scenario_id: str
    robot_id: str
    workspace_id: str = "ws-sim"
    site_id: str = "site-munich-1"
    target_x_m: float = Field(ge=-100.0, le=100.0)
    target_y_m: float = Field(ge=-100.0, le=100.0)
    linear_speed_mps: float = Field(default=0.8, gt=0.0, le=2.0)


class ValidateWeightsBody(BaseModel):
    filename: str = Field(min_length=1, max_length=128)
    content_base64: str = Field(min_length=1)


class InstallLicenseBody(BaseModel):
    license_jws: str = Field(min_length=16)


class BillingOwnerBody(BaseModel):
    user_id: str = Field(min_length=1, max_length=256)


class SCIMUserBody(BaseModel):
    user: dict[str, Any]


@dataclass
class ControlPlaneContainer:
    """Inversion-of-Control container connecting Community Core & optional plugins."""

    settings: RobotOpsSettings
    verifier: IdentityVerifierPort
    tenant_repo: TenantOrgRepositoryPort
    audit_repo: AuditChainPort
    quotas: CommunityQuotaEvaluator
    registry: RobotRegistryService
    policy_engine: PolicyDecisionEngine
    mission_engine: MissionEngine
    transport: AdapterTransportPort | None = None
    billing_port: BillingPort | None = None
    license_port: OfflineLicensePort | None = None
    mission_store: MissionOpsStorePort | None = None
    enterprise_store: EnterpriseOpsStorePort | None = None
    telemetry_archive: OrgIsolatedObjectArchive | None = None
    scim_directory: Any = None
    db_engine: AsyncEngine | None = None
    identity_store: IdentityStorePort | None = None
    browser_login: OIDCBrowserLogin | None = None
    session_cookies: SessionCookies | None = None
    hosted: HostedSubscriptions | None = None
    sse_subscribers: dict[str, list[asyncio.Queue[str]]] = field(default_factory=dict)
    edge_command_queues: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    received_edge_event_keys: set[str] = field(default_factory=set)

    async def publish_event(self, org_id: str, kind: str, payload: dict[str, Any]) -> None:
        channel = namespaced_sse_channel(org_id, "control")
        msg = json.dumps({"channel": channel, "kind": kind, "data": payload}, default=str)
        for queue in self.sse_subscribers.get(channel, []):
            await queue.put(msg)


def _build_telemetry_archive(settings: RobotOpsSettings) -> OrgIsolatedObjectArchive:
    spool_root = Path(settings.telemetry_spool_dir)
    if settings.telemetry_endpoint:
        cfg = S3SigV4Config(
            endpoint_url=settings.telemetry_endpoint,
            bucket=settings.telemetry_bucket,
            access_key=os.environ.get("ROBOTOPS_S3_ACCESS_KEY"),
            secret_key=os.environ.get("ROBOTOPS_S3_SECRET_KEY"),
        )
        return OrgIsolatedObjectArchive(s3=cfg, posix_root=spool_root / "objects")
    return OrgIsolatedObjectArchive(posix_root=spool_root / "objects")


def _load_enterprise_components(
    settings: RobotOpsSettings,
    policy: PolicyDecisionEngine,
) -> tuple[BillingPort, OfflineLicensePort, Any]:
    from importlib.metadata import entry_points

    eps = [ep for ep in entry_points(group="robotops.plugins") if ep.name == "enterprise"]
    if not eps:
        raise RuntimeError(
            "ROBOTOPS_EDITION=enterprise requires an installed 'enterprise' edition plugin"
        )
    plugin_fn = eps[0].load()
    result: tuple[BillingPort, OfflineLicensePort, Any] = plugin_fn(
        settings=settings, policy=policy
    )
    return result


def wire_identity_and_billing(ctr: ControlPlaneContainer) -> None:
    """Browser sign-in, sessions and (Sensifai-hosted) marketplace subscriptions."""
    settings = ctr.settings
    if ctr.identity_store is None:
        if isinstance(ctr.tenant_repo, InMemoryTenantOrgRepository):
            ctr.identity_store = InMemoryIdentityStore(ctr.tenant_repo)
        else:
            ctr.identity_store = InMemoryIdentityStore()
    if settings.login_oidc_enabled and ctr.browser_login is None:
        discovery = settings.login_discovery_url()
        assert discovery and settings.login_oidc_client_id and settings.login_oidc_client_secret
        ctr.browser_login = OIDCBrowserLogin(
            discovery_url=discovery,
            client_id=settings.login_oidc_client_id,
            client_secret=settings.login_oidc_client_secret,
            scopes=settings.login_oidc_scopes,
            http_timeout_s=settings.oidc_http_timeout_s,
        )
    if ctr.session_cookies is None:
        secret = settings.session_secret
        if not secret:
            # Dev only (validate_deployment requires a real secret in staging/production).
            secret = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
        ctr.session_cookies = SessionCookies(
            secret=secret,
            secure=bool(settings.public_url and settings.public_url.startswith("https://")),
            ttl_s=settings.session_ttl_s,
        )
    if settings.is_sensifai_hosted and ctr.hosted is None:
        billing = ctr.billing_port
        source = getattr(billing, "subscription_source", None)
        parse = getattr(billing, "parse_subscription", None)
        ctr.hosted = HostedSubscriptions(
            settings=settings,
            store=ctr.identity_store,
            enterprise_store=ctr.enterprise_store,
            source=source,
            parse=parse,
            plan_map=getattr(billing, "plan_map", None),
        )


def _build_default_container(settings: RobotOpsSettings) -> ControlPlaneContainer:
    settings.validate_deployment()
    if settings.environment == "production":
        if settings.use_in_memory_repos:
            raise RuntimeError("ROBOTOPS_USE_IN_MEMORY_REPOS is forbidden in production")
        if settings.allow_insecure_local_dev_tokens:
            raise RuntimeError(
                "ROBOTOPS_ALLOW_INSECURE_LOCAL_DEV_TOKENS is forbidden in production"
            )

    policy = PolicyDecisionEngine()
    quotas = CommunityQuotaEvaluator(settings)
    archive = _build_telemetry_archive(settings)
    spool_dir = Path(settings.telemetry_spool_dir)

    db_engine: AsyncEngine | None = None
    tenant_repo: TenantOrgRepositoryPort
    audit_repo: AuditChainPort
    mission_store: MissionOpsStorePort
    enterprise_store: EnterpriseOpsStorePort
    identity_store: IdentityStorePort | None = None

    if settings.use_in_memory_repos:
        registry = RobotRegistryService(InMemoryRobotRegistryStore())
        audit_repo = InMemoryAuditChainRepository()
        tenant_repo = InMemoryTenantOrgRepository()
        mission_store = InMemoryMissionOpsStore()
        enterprise_store = InMemoryEnterpriseOpsStore()
    else:
        db_engine = create_app_engine(settings.database_url)
        sf = create_session_factory(db_engine)
        tenant_repo = PgTenantOrgRepository(sf)
        audit_repo = PgAuditChainRepository(sf)
        registry = RobotRegistryService(PgRobotRegistryStore(sf))
        mission_store = PgMissionOpsStore(sf)
        enterprise_store = PgEnterpriseOpsStore(sf)
        identity_store = PgIdentityStore(sf)

    transport = RoutingAdapterTransport(registry=registry, mission_store=mission_store)
    verifier = OIDCJWKSVerifier(
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        jwks_url=settings.oidc_jwks_url,
        required_resource=settings.oidc_required_resource,
        jwks_cache_ttl_s=settings.oidc_jwks_cache_ttl_s,
        http_timeout_s=settings.oidc_http_timeout_s,
    )

    billing_port: BillingPort | None = None
    license_port: OfflineLicensePort | None = None
    scim_dir: Any = None
    if settings.edition == "enterprise":
        billing_port, license_port, scim_dir = _load_enterprise_components(settings, policy)

    container = ControlPlaneContainer(
        settings=settings,
        verifier=verifier,
        tenant_repo=tenant_repo,
        audit_repo=audit_repo,
        quotas=quotas,
        registry=registry,
        policy_engine=policy,
        mission_engine=MissionEngine(
            registry=registry,
            policy=policy,
            audit_repo=audit_repo,
            store=mission_store,
            default_transport=transport,
            telemetry_archive=archive,
            telemetry_spool_dir=spool_dir,
        ),
        transport=transport,
        billing_port=billing_port,
        license_port=license_port,
        mission_store=mission_store,
        enterprise_store=enterprise_store,
        telemetry_archive=archive,
        scim_directory=scim_dir,
        db_engine=db_engine,
    )
    container.identity_store = identity_store
    wire_identity_and_billing(container)
    container.mission_engine._event_sink = container.publish_event
    return container


def _require_enterprise(ctr: ControlPlaneContainer) -> None:
    if ctr.settings.edition != "enterprise":
        raise EditionRequiredError(
            "This endpoint requires Sensifai RobotOps Enterprise Edition"
        )


async def _assert_billing_allows(
    ctr: ControlPlaneContainer, *, org_id: str, action: str
) -> None:
    if action in SAFETY_EXEMPT_ACTIONS or ctr.billing_port is None:
        return
    if ctr.hosted is not None:
        decision = await ctr.hosted.access(org_id=org_id)
        if decision.state == "readonly_non_safety":
            where = ctr.hosted.marketplace_url or "the Sensifai Marketplace"
            raise BillingGraceError(
                f"Organization {org_id!r} has no active RobotOps subscription "
                f"({decision.reason}); choose a plan at {where}. E-Stop, mission cancel and "
                "reconcile remain available."
            )
        return
    state = (
        await ctr.enterprise_store.get_billing_state(org_id=org_id)
        if ctr.enterprise_store is not None
        else await ctr.billing_port.get_entitlement_state(org_id=org_id)
    )
    if state == "readonly_non_safety":
        raise BillingGraceError(
            f"Organization {org_id!r} billing suspended; non-safety mutations locked "
            "(safety E-Stop, mission cancel & reconcile remain active)"
        )


def create_control_app(
    *,
    settings: RobotOpsSettings | None = None,
    container: ControlPlaneContainer | None = None,
    extra_routers: list[APIRouter] | None = None,
) -> FastAPI:
    """Build documented FastAPI Control Plane application."""
    cfg = settings or RobotOpsSettings()
    ctr = container or _build_default_container(cfg)

    def _mission_store() -> MissionOpsStorePort:
        return ctr.mission_store or ctr.mission_engine._store

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if ctr.db_engine is not None and ctr.settings.strict_runtime_role_check:
            await assert_runtime_role_not_bypass_rls(ctr.db_engine)
        if ctr.telemetry_archive is not None and ctr.settings.telemetry_endpoint:
            try:
                await ctr.telemetry_archive.ensure_s3_bucket()
            except Exception as exc:
                logging.getLogger(__name__).warning("Telemetry bucket check deferred: %s", exc)
        try:
            yield
        finally:
            if ctr.db_engine is not None:
                await ctr.db_engine.dispose()

    app = FastAPI(
        title="Sensifai RobotOps Control Plane",
        version="1.0.0-rc.1",
        description="Universal Robotics Operating Platform REST & SSE Control Plane",
        lifespan=lifespan,
    )
    app.state.container = ctr

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RobotOpsError)
    async def _handle_robotops_error(_req: Request, exc: RobotOpsError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status,
            content={"error": {"code": exc.error_code, "message": str(exc)}},
        )

    async def get_principal(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> AuthenticatedPrincipal:
        if not authorization:
            from_session = await principal_from_session(ctr, request)
            if from_session is not None:
                return from_session
        if not authorization or not authorization.startswith("Bearer "):
            raise AuthenticationError("Missing Bearer token in Authorization header")
        principal = await ctr.verifier.verify_bearer_token(authorization)
        if principal.kind == PrincipalKind.AI_AGENT and principal.agent_id:
            agent = await ctr.tenant_repo.get_agent_principal(
                org_id=principal.org_id, agent_id=principal.agent_id
            )
            if agent is not None and agent.revoked:
                raise AuthenticationError(
                    f"Agent principal {principal.agent_id!r} has been revoked"
                )
            return principal
        org = await ctr.tenant_repo.get_organization(org_id=principal.org_id)
        if org is not None and hasattr(ctr.tenant_repo, "list_org_members"):
            members = await ctr.tenant_repo.list_org_members(org_id=principal.org_id)
            match = next((m for m in members if m.user_id == principal.sub), None)
            if match is None or match.status != "active":
                raise PermissionDeniedError(
                    f"User {principal.sub!r} is not an active member of org {principal.org_id!r}"
                )
            if match.role != principal.role:
                return AuthenticatedPrincipal(
                    sub=principal.sub,
                    org_id=principal.org_id,
                    kind=principal.kind,
                    role=match.role,
                    agent_id=principal.agent_id,
                    delegated_user_id=principal.delegated_user_id,
                    allowed_workspace_ids=principal.allowed_workspace_ids,
                    allowed_site_ids=principal.allowed_site_ids,
                    allowed_capabilities=principal.allowed_capabilities,
                    max_risk_class=principal.max_risk_class,
                )
        return principal

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz() -> dict[str, Any]:
        db_ok = True
        if ctr.db_engine is not None:
            try:
                async with ctr.db_engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
            except Exception as exc:
                raise HTTPException(
                    status_code=503, detail=f"PostgreSQL readiness failed: {exc}"
                ) from exc
        return {
            "status": "ready",
            "edition": ctr.settings.edition,
            "persistence": "memory" if ctr.db_engine is None else "postgresql",
            "database_ok": db_ok,
        }

    @app.get("/api/v1/meta/edition")
    async def edition_meta() -> dict[str, Any]:
        return {
            "edition": ctr.settings.edition,
            "environment": ctr.settings.environment,
            "contract_version": CONTRACT_VERSION,
            "persistence": "memory" if ctr.db_engine is None else "postgresql",
            "billing_enabled": ctr.billing_port is not None,
            "offline_license_enabled": ctr.license_port is not None,
            "installation_id": ctr.settings.installation_id,
            "oidc_issuer": ctr.settings.oidc_issuer,
            "oidc_audience": ctr.settings.oidc_audience,
            "deployment_mode": ctr.settings.deployment_mode,
            "browser_sign_in": ctr.browser_login is not None,
            "marketplace_url": ctr.settings.marketplace_listing_url()
            if ctr.settings.is_sensifai_hosted
            else None,
        }

    @app.get("/api/v1/orgs")
    async def list_orgs(
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        if hasattr(ctr.tenant_repo, "list_user_organizations"):
            orgs = await ctr.tenant_repo.list_user_organizations(user_id=principal.sub)
            if orgs:
                return [o.model_dump(mode="json") for o in orgs]
        own_org = await ctr.tenant_repo.get_organization(org_id=principal.org_id)
        return [own_org.model_dump(mode="json")] if own_org is not None else []

    @app.post("/api/v1/orgs", status_code=201)
    async def create_org(
        body: CreateOrgBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, body.org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=body.org_id)
        if hasattr(ctr.tenant_repo, "count_total_organizations"):
            count = int(await ctr.tenant_repo.count_total_organizations())
            await ctr.quotas.assert_quota_allows(
                org_id=body.org_id, resource="orgs", current_count=count, action="org.create"
            )
        org = OrganizationRecord(
            org_id=body.org_id,
            slug=body.slug,
            display_name=body.display_name,
            edition=ctr.settings.edition,
        )
        owner = OrgMembershipRecord(
            org_id=body.org_id,
            user_id=body.owner_user_id,
            email=body.owner_email,
            role=OrgRole.OWNER,
        )
        created = await ctr.tenant_repo.create_organization(org=org, owner=owner)
        return dict(created.model_dump(mode="json"))

    @app.get("/api/v1/orgs/{org_id}")
    async def get_org(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        org = await ctr.tenant_repo.get_organization(org_id=org_id)
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        return dict(org.model_dump(mode="json"))

    @app.post("/api/v1/orgs/{org_id}/workspaces", status_code=201)
    async def create_workspace(
        org_id: str,
        body: CreateWorkspaceBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        await _assert_billing_allows(ctr, org_id=org_id, action="admin.workspace_create")
        ws_list = await ctr.tenant_repo.list_workspaces(org_id=org_id)
        await ctr.quotas.assert_quota_allows(
            org_id=org_id, resource="workspaces", current_count=len(ws_list)
        )
        ws = WorkspaceRecord(
            workspace_id=body.workspace_id,
            org_id=org_id,
            slug=body.slug,
            kind=body.kind,
            display_name=body.display_name,
        )
        created = await ctr.tenant_repo.create_workspace(workspace=ws)
        return dict(created.model_dump(mode="json"))

    @app.get("/api/v1/orgs/{org_id}/workspaces")
    async def list_workspaces(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        items = await ctr.tenant_repo.list_workspaces(org_id=org_id)
        return [w.model_dump(mode="json") for w in items]

    @app.post("/api/v1/orgs/{org_id}/sites", status_code=201)
    async def create_site(
        org_id: str,
        body: CreateSiteBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_WRITE, target_org_id=org_id)
        await _assert_billing_allows(ctr, org_id=org_id, action="admin.site_create")
        site = SiteRecord(
            site_id=body.site_id,
            org_id=org_id,
            workspace_id=body.workspace_id,
            name=body.name,
            timezone=body.timezone,
        )
        created = await ctr.tenant_repo.create_site(site=site)
        return dict(created.model_dump(mode="json"))

    @app.get("/api/v1/orgs/{org_id}/sites")
    async def list_sites(
        org_id: str,
        workspace_id: str | None = None,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        items = await ctr.tenant_repo.list_sites(org_id=org_id, workspace_id=workspace_id)
        return [s.model_dump(mode="json") for s in items]

    @app.post("/api/v1/orgs/{org_id}/teams", status_code=201)
    async def create_team(
        org_id: str,
        body: CreateTeamBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.TEAM_MANAGE, target_org_id=org_id)
        created = await ctr.tenant_repo.create_team(
            team=TeamRecord(
                team_id=body.team_id,
                org_id=org_id,
                name=body.name,
                description=body.description,
            )
        )
        return dict(created.model_dump(mode="json"))

    @app.get("/api/v1/orgs/{org_id}/teams")
    async def list_teams(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        teams = await ctr.tenant_repo.list_teams(org_id=org_id)
        return [t.model_dump(mode="json") for t in teams]

    @app.post("/api/v1/orgs/{org_id}/teams/{team_id}/members", status_code=201)
    async def add_team_member(
        org_id: str,
        team_id: str,
        body: AddTeamMemberBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.TEAM_MANAGE, target_org_id=org_id)
        added = await ctr.tenant_repo.add_team_member(
            membership=TeamMembershipRecord(team_id=team_id, org_id=org_id, user_id=body.user_id)
        )
        return dict(added.model_dump(mode="json"))

    @app.get("/api/v1/orgs/{org_id}/members")
    async def list_org_members(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        members = await ctr.tenant_repo.list_org_members(org_id=org_id)
        return [m.model_dump(mode="json") for m in members]

    @app.post("/api/v1/orgs/{org_id}/members", status_code=201)
    async def add_org_member(
        org_id: str,
        body: AddMemberBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        existing = await ctr.tenant_repo.list_org_members(org_id=org_id)
        await ctr.quotas.assert_quota_allows(
            org_id=org_id, resource="users", current_count=len(existing)
        )
        if body.invite or not body.user_id:
            member = OrgMembershipRecord(
                org_id=org_id,
                user_id=invitation_user_id(body.email),
                email=body.email.strip().lower(),
                role=body.role,
                status="invited",
            )
        else:
            member = OrgMembershipRecord(
                org_id=org_id, user_id=body.user_id, email=body.email, role=body.role
            )
        added = await ctr.tenant_repo.add_org_member(member=member)
        return dict(added.model_dump(mode="json"))

    @app.patch("/api/v1/orgs/{org_id}/members/{user_id}")
    async def update_org_member_role(
        org_id: str,
        user_id: str,
        body: UpdateMemberRoleBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        updated = await ctr.tenant_repo.update_org_member_role(
            org_id=org_id, user_id=user_id, new_role=body.role
        )
        return dict(updated.model_dump(mode="json"))

    @app.delete("/api/v1/orgs/{org_id}/members/{user_id}", status_code=204)
    async def remove_org_member(
        org_id: str,
        user_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> None:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        await ctr.tenant_repo.remove_org_member(org_id=org_id, user_id=user_id)

    @app.post("/api/v1/orgs/{org_id}/agents", status_code=201)
    async def register_agent(
        org_id: str,
        body: RegisterAgentBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        await _assert_billing_allows(ctr, org_id=org_id, action="admin.agent_create")
        agent = AgentPrincipalRecord(
            agent_id=body.agent_id,
            org_id=org_id,
            delegated_user_id=body.delegated_user_id,
            display_name=body.display_name,
            role_scope=body.role_scope,
            allowed_workspace_ids=body.allowed_workspace_ids,
            allowed_site_ids=body.allowed_site_ids,
            allowed_capabilities=body.allowed_capabilities,
            max_risk_class=body.max_risk_class,
        )
        created = await ctr.tenant_repo.create_agent_principal(agent=agent)
        return dict(created.model_dump(mode="json"))

    @app.get("/api/v1/orgs/{org_id}/agents")
    async def list_agents(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        agents = await ctr.tenant_repo.list_agents(org_id=org_id)
        return [a.model_dump(mode="json") for a in agents]

    @app.post("/api/v1/orgs/{org_id}/agents/{agent_id}/revoke")
    async def revoke_agent(
        org_id: str,
        agent_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        revoked = await ctr.tenant_repo.revoke_agent_principal(
            org_id=org_id, agent_id=agent_id
        )
        return dict(revoked.model_dump(mode="json"))

    @app.post("/api/v1/orgs/{org_id}/robots", status_code=201)
    async def register_robot(
        org_id: str,
        robot: CanonicalRobot,
        adapter_url: str | None = None,
        x_robotops_adapter_url: str | None = Header(default=None),
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        assert_api_org_match(org_id, robot.org_id)
        require_permission(principal, permission=Permission.SITE_WRITE, target_org_id=org_id)
        await _assert_billing_allows(ctr, org_id=org_id, action="admin.robot_create")
        existing = await ctr.registry.list_robots(org_id=org_id)
        already_exists = any(r.robot_id == robot.robot_id for r in existing)
        if not already_exists:
            await ctr.quotas.assert_quota_allows(
                org_id=org_id, resource="robots", current_count=len(existing)
            )
        eff_url = adapter_url or x_robotops_adapter_url
        saved = await ctr.registry.register_robot(robot, adapter_url=eff_url)
        await ctr.publish_event(org_id, "robot.registered", saved.model_dump(mode="json"))
        return dict(saved.model_dump(mode="json"))

    @app.get("/api/v1/orgs/{org_id}/robots")
    async def list_robots(
        org_id: str,
        workspace_id: str | None = None,
        site_id: str | None = None,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_READ, target_org_id=org_id)
        items = await ctr.registry.list_robots(
            org_id=org_id, workspace_id=workspace_id, site_id=site_id
        )
        return [r.model_dump(mode="json") for r in items]

    @app.get("/api/v1/orgs/{org_id}/robots/{robot_id}")
    async def get_robot(
        org_id: str,
        robot_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_READ, target_org_id=org_id)
        robot = await ctr.registry.get_robot(org_id=org_id, robot_id=robot_id)
        url = await ctr.registry.get_adapter_url(org_id=org_id, robot_id=robot_id)
        health = await ctr.registry.get_live_health(org_id=org_id, robot_id=robot_id)
        out = dict(robot.model_dump(mode="json"))
        out["adapter_url"] = url
        out["last_health"] = health.model_dump(mode="json") if health else None
        return out

    @app.put("/api/v1/orgs/{org_id}/robots/{robot_id}/adapter-endpoint")
    async def set_robot_adapter_endpoint(
        org_id: str,
        robot_id: str,
        body: SetAdapterEndpointBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_WRITE, target_org_id=org_id)
        await ctr.registry.set_adapter_url(
            org_id=org_id, robot_id=robot_id, adapter_url=body.adapter_url
        )
        return {"robot_id": robot_id, "adapter_url": body.adapter_url}

    @app.post("/api/v1/orgs/{org_id}/robots/{robot_id}/probe")
    async def probe_robot_health(
        org_id: str,
        robot_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_READ, target_org_id=org_id)
        robot = await ctr.registry.get_robot(org_id=org_id, robot_id=robot_id)
        transport = ctr.transport or ctr.mission_engine._transport
        if transport is None:
            raise ConflictError("No transport configured for robot health probe")
        try:
            health = await transport.probe_health(robot=robot)
            updated = await ctr.registry.update_live_health(
                org_id=org_id, robot_id=robot_id, health=health
            )
            await ctr.publish_event(
                org_id, "robot.health", {"robot_id": robot_id, **health.model_dump(mode="json")}
            )
            return {
                "reachable": health.ros_ok and health.active_health_ping_ok,
                "robot": updated.model_dump(mode="json"),
                "health": health.model_dump(mode="json"),
            }
        except Exception as exc:
            offline = AdapterHealthResponse(
                adapter_id=robot.adapter_id,
                adapter_version=robot.adapter_version,
                middleware=robot.middleware,
                ros_ok=False,
                active_health_ping_ok=False,
                freshness_ms=999_999,
                estop_asserted="unknown",
            )
            updated = await ctr.registry.update_live_health(
                org_id=org_id, robot_id=robot_id, health=offline
            )
            return {
                "reachable": False,
                "error": str(exc),
                "robot": updated.model_dump(mode="json"),
                "health": offline.model_dump(mode="json"),
            }

    @app.post("/api/v1/orgs/{org_id}/robots/{robot_id}/estop")
    async def estop_robot(
        org_id: str,
        robot_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_ESTOP, target_org_id=org_id)
        await ctr.quotas.assert_quota_allows(
            org_id=org_id, resource="robots", current_count=9999, action="robot.estop"
        )
        res = await ctr.mission_engine.handle_robot_estop(
            org_id=org_id, robot_id=robot_id
        )
        await ctr.publish_event(org_id, "robot.estop", {"robot_id": robot_id})
        robot_payload = dict(res["robot"])
        robot_payload["cancelled_mission_id"] = res["cancelled_mission_id"]
        return robot_payload

    @app.post("/api/v1/orgs/{org_id}/robots/{robot_id}/estop/clear")
    async def clear_estop_robot(
        org_id: str,
        robot_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_ESTOP, target_org_id=org_id)
        updated = await ctr.registry.clear_estop(org_id=org_id, robot_id=robot_id)
        return dict(updated.model_dump(mode="json"))

    @app.post("/api/v1/orgs/{org_id}/missions", status_code=201)
    async def create_mission(
        org_id: str,
        body: CreateMissionBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        assert_api_org_match(org_id, body.spec.org_id)
        await _assert_billing_allows(ctr, org_id=org_id, action="mission.create")
        rec = await ctr.mission_engine.create_mission(
            principal=principal,
            spec=body.spec,
            risk_class=body.risk_class,
            require_four_eyes=body.require_four_eyes,
        )
        return rec.to_summary()

    @app.get("/api/v1/orgs/{org_id}/missions")
    async def list_missions(
        org_id: str,
        workspace_id: str | None = None,
        site_id: str | None = None,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_READ, target_org_id=org_id)
        items = await ctr.mission_engine.list_missions(
            org_id=org_id, workspace_id=workspace_id, site_id=site_id
        )
        return [m.to_summary() for m in items]

    @app.get("/api/v1/orgs/{org_id}/missions/{mission_id}")
    async def get_mission(
        org_id: str,
        mission_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_READ, target_org_id=org_id)
        return (
            await ctr.mission_engine.get_mission(org_id=org_id, mission_id=mission_id)
        ).to_summary()

    @app.get("/api/v1/orgs/{org_id}/missions/{mission_id}/evidence")
    async def get_mission_evidence(
        org_id: str,
        mission_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.TELEMETRY_READ, target_org_id=org_id)
        rec = await ctr.mission_engine.get_mission(org_id=org_id, mission_id=mission_id)
        artifacts = await _mission_store().list_telemetry_artifacts(
            org_id=org_id, mission_id=mission_id
        )
        decoded_frames: list[dict[str, Any]] = []
        if artifacts and ctr.telemetry_archive is not None:
            try:
                raw = await ctr.telemetry_archive.get_object(
                    caller_org_id=org_id, object_key=str(artifacts[0]["object_key"])
                )
                tmp = Path(ctr.settings.telemetry_spool_dir) / f"inspect-{mission_id}.mcap"
                tmp.parent.mkdir(parents=True, exist_ok=True)
                tmp.write_bytes(raw)
                decoded_frames = read_mcap_messages(tmp)
                tmp.unlink(missing_ok=True)
            except Exception:
                decoded_frames = []
        return {
            "mission_id": mission_id,
            "state": rec.state.value,
            "evidence": rec.evidence.model_dump(mode="json") if rec.evidence else None,
            "telemetry_artifacts": artifacts,
            "mcap_frames": decoded_frames,
        }

    @app.post("/api/v1/orgs/{org_id}/missions/{mission_id}/approve")
    async def approve_mission(
        org_id: str,
        mission_id: str,
        body: ApprovalDecisionBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        rec = await ctr.mission_engine.decide_approval(
            principal=principal,
            org_id=org_id,
            mission_id=mission_id,
            decision=body.decision,
            expected_digest_sha256=body.expected_digest_sha256,
        )
        return rec.to_summary()

    @app.post("/api/v1/orgs/{org_id}/missions/{mission_id}/dispatch")
    async def dispatch_mission(
        org_id: str,
        mission_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        await _assert_billing_allows(ctr, org_id=org_id, action="mission.dispatch")
        rec = await ctr.mission_engine.dispatch_mission(
            principal=principal, org_id=org_id, mission_id=mission_id
        )
        return rec.to_summary()

    @app.post("/api/v1/orgs/{org_id}/missions/{mission_id}/retry")
    async def retry_mission(
        org_id: str,
        mission_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_DISPATCH, target_org_id=org_id)
        await ctr.mission_engine.retry_mission(org_id=org_id, mission_id=mission_id)
        return {"status": "retry_permitted"}

    @app.post("/api/v1/orgs/{org_id}/missions/{mission_id}/cancel")
    async def cancel_mission(
        org_id: str,
        mission_id: str,
        body: CancelBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        await ctr.quotas.assert_quota_allows(
            org_id=org_id, resource="robots", current_count=9999, action="mission.cancel"
        )
        rec = await ctr.mission_engine.cancel_mission(
            principal=principal, org_id=org_id, mission_id=mission_id, reason=body.reason
        )
        return rec.to_summary()

    @app.post("/api/v1/orgs/{org_id}/missions/{mission_id}/reconcile")
    async def reconcile_mission(
        org_id: str,
        mission_id: str,
        body: ReconcileBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        rec = await ctr.mission_engine.reconcile_mission(
            principal=principal,
            org_id=org_id,
            mission_id=mission_id,
            resolution=body.resolution,
            note=body.note,
        )
        return rec.to_summary()

    @app.get("/api/v1/orgs/{org_id}/telemetry")
    async def list_telemetry(
        org_id: str,
        robot_id: str | None = None,
        mission_id: str | None = None,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.TELEMETRY_READ, target_org_id=org_id)
        return await _mission_store().list_telemetry_artifacts(
            org_id=org_id, robot_id=robot_id, mission_id=mission_id
        )

    @app.post("/api/v1/orgs/{org_id}/telemetry/record", status_code=201)
    async def record_telemetry(
        org_id: str,
        body: RecordTelemetryBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_WRITE, target_org_id=org_id)
        spool = Path(ctr.settings.telemetry_spool_dir)
        archive = ctr.telemetry_archive or OrgIsolatedObjectArchive(posix_root=spool / "objects")
        fname = f"rec-{uuid.uuid4().hex[:10]}.mcap"
        tmp = spool / "staging" / org_id / fname

        def _write() -> tuple[bytes, str, int]:
            tmp.parent.mkdir(parents=True, exist_ok=True)
            res = record_telemetry_mcap(
                output_path=tmp, topic=body.topic, records=body.records
            )
            return tmp.read_bytes(), res.sha256, res.message_count

        data, sha256, count = await asyncio.to_thread(_write)
        uri = await archive.put_object(
            caller_org_id=org_id,
            site_id=body.site_id,
            robot_id=body.robot_id,
            filename=fname,
            data=data,
        )
        obj_key = f"orgs/{org_id}/sites/{body.site_id}/robots/{body.robot_id}/{fname}"
        return await _mission_store().record_telemetry_artifact(
            org_id=org_id,
            artifact={
                "workspace_id": body.workspace_id,
                "site_id": body.site_id,
                "robot_id": body.robot_id,
                "mission_id": body.mission_id,
                "object_key": obj_key,
                "storage_uri": uri,
                "sha256": sha256,
                "size_bytes": len(data),
                "message_count": count,
                "topic": body.topic,
            },
        )

    @app.get("/api/v1/orgs/{org_id}/telemetry/{artifact_id}/messages")
    async def read_telemetry_artifact(
        org_id: str,
        artifact_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.TELEMETRY_READ, target_org_id=org_id)
        artifacts = await _mission_store().list_telemetry_artifacts(org_id=org_id)
        art = next((a for a in artifacts if a.get("artifact_id") == artifact_id), None)
        if art is None:
            raise HTTPException(status_code=404, detail="Telemetry artifact not found")
        archive = ctr.telemetry_archive or OrgIsolatedObjectArchive(
            posix_root=Path(ctr.settings.telemetry_spool_dir) / "objects"
        )
        raw = await archive.get_object(
            caller_org_id=org_id, object_key=str(art["object_key"])
        )
        tmp = Path(ctr.settings.telemetry_spool_dir) / f"read-{artifact_id}.mcap"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(raw)
        frames = read_mcap_messages(tmp)
        tmp.unlink(missing_ok=True)
        return {"artifact": art, "messages": frames}

    @app.get("/api/v1/orgs/{org_id}/sim/runs")
    async def list_sim_runs(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_READ, target_org_id=org_id)
        return await _mission_store().list_sim_runs(org_id=org_id)

    @app.post("/api/v1/orgs/{org_id}/sim/runs", status_code=201)
    async def run_sim_scenario(
        org_id: str,
        body: RunSimScenarioBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ROBOT_DISPATCH, target_org_id=org_id)
        await _assert_billing_allows(ctr, org_id=org_id, action="sim.run")
        spool = Path(ctr.settings.telemetry_spool_dir)
        sim_dir = spool / "sim" / org_id
        spec = SimScenarioSpec(
            scenario_id=body.scenario_id,
            org_id=org_id,
            robot_id=body.robot_id,
            target_x_m=body.target_x_m,
            target_y_m=body.target_y_m,
            linear_speed_mps=body.linear_speed_mps,
        )
        res = await asyncio.to_thread(
            run_kinematics_scenario, spec, artifact_dir=sim_dir
        )
        mcap_uri: str | None = None
        if res.mcap_path is not None:
            archive = ctr.telemetry_archive or OrgIsolatedObjectArchive(
                posix_root=spool / "objects"
            )
            raw = res.mcap_path.read_bytes()
            fname = f"sim-{body.scenario_id}-{uuid.uuid4().hex[:6]}.mcap"
            mcap_uri = await archive.put_object(
                caller_org_id=org_id,
                site_id=body.site_id,
                robot_id=body.robot_id,
                filename=fname,
                data=raw,
            )
            await _mission_store().record_telemetry_artifact(
                org_id=org_id,
                artifact={
                    "workspace_id": body.workspace_id,
                    "site_id": body.site_id,
                    "robot_id": body.robot_id,
                    "mission_id": None,
                    "object_key": (
                        f"orgs/{org_id}/sites/{body.site_id}/robots/{body.robot_id}/{fname}"
                    ),
                    "storage_uri": mcap_uri,
                    "sha256": res.mcap_sha256 or "",
                    "size_bytes": len(raw),
                    "message_count": res.steps_executed,
                    "topic": "/sim/odom",
                },
            )
        return await _mission_store().record_sim_run(
            org_id=org_id,
            run={
                "scenario_id": res.scenario_id,
                "robot_id": body.robot_id,
                "passed": res.passed,
                "steps_executed": res.steps_executed,
                "sim_time_s": res.sim_time_s,
                "final_pose": res.final_pose,
                "mcap_artifact_uri": mcap_uri,
                "mcap_sha256": res.mcap_sha256,
            },
        )

    @app.post("/api/v1/orgs/{org_id}/sim/validate-weights")
    async def validate_weights(
        org_id: str,
        body: ValidateWeightsBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_WRITE, target_org_id=org_id)
        spool = Path(ctr.settings.telemetry_spool_dir) / "weights_check"
        spool.mkdir(parents=True, exist_ok=True)
        safe_name = Path(body.filename).name
        target = spool / f"{uuid.uuid4().hex[:8]}-{safe_name}"
        try:
            raw = base64.b64decode(body.content_base64, validate=True)
            target.write_bytes(raw)
            header = validate_safetensors_artifact(target)
            return {"valid": True, "filename": safe_name, "header_keys": list(header.keys())}
        except (UnsafeModelWeightError, ValueError) as exc:
            raise HTTPException(
                status_code=400,
                detail={"code": "UNSAFE_MODEL_WEIGHT", "message": str(exc)},
            ) from exc
        finally:
            target.unlink(missing_ok=True)

    @app.get("/api/v1/orgs/{org_id}/edge/gateways")
    async def list_gateways(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        return await ctr.registry.list_gateways(org_id=org_id)

    @app.get("/api/v1/orgs/{org_id}/diagnostics")
    async def get_diagnostics(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.AUDIT_READ, target_org_id=org_id)
        robots = await ctr.registry.list_robots(org_id=org_id)
        gateways = await ctr.registry.list_gateways(org_id=org_id)
        valid, count = await ctr.audit_repo.verify_org_chain(org_id=org_id)
        pg_role_info: dict[str, Any] = {"mode": "in_memory"}
        if ctr.db_engine is not None:
            role_name, is_super, is_bypass = await assert_runtime_role_not_bypass_rls(
                ctr.db_engine
            )
            pg_role_info = {
                "mode": "postgresql",
                "role": role_name,
                "rolsuper": is_super,
                "rolbypassrls": is_bypass,
                "rls_enforced": not is_super and not is_bypass,
            }
        return {
            "org_id": org_id,
            "edition": ctr.settings.edition,
            "environment": ctr.settings.environment,
            "persistence": pg_role_info,
            "telemetry_archive": (
                ctr.settings.telemetry_endpoint or str(Path(ctr.settings.telemetry_spool_dir))
            ),
            "robot_count": len(robots),
            "online_robots": sum(1 for r in robots if r.connection_state.value == "online"),
            "gateway_count": len(gateways),
            "audit_chain_valid": valid,
            "audit_entries": count,
        }

    @app.get("/api/v1/orgs/{org_id}/audit")
    async def list_audit(
        org_id: str,
        limit: int = 100,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> list[dict[str, Any]]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.AUDIT_READ, target_org_id=org_id)
        items = await ctr.audit_repo.list_decisions(org_id=org_id, limit=limit)
        return [item.model_dump(mode="json") for item in items]

    @app.get("/api/v1/orgs/{org_id}/audit/verify")
    async def verify_audit(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.AUDIT_READ, target_org_id=org_id)
        valid, count = await ctr.audit_repo.verify_org_chain(org_id=org_id)
        return {"org_id": org_id, "chain_valid": valid, "count": count}

    @app.get("/api/v1/orgs/{org_id}/entitlements")
    async def org_entitlements(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        workspaces = await ctr.tenant_repo.list_workspaces(org_id=org_id)
        robots = await ctr.registry.list_robots(org_id=org_id)
        members = (
            await ctr.tenant_repo.list_org_members(org_id=org_id)
            if hasattr(ctr.tenant_repo, "list_org_members")
            else []
        )
        billing_state = "community_open_core"
        lic_meta: dict[str, Any] | None = None
        if ctr.settings.edition == "enterprise":
            billing_state = "active"
            if ctr.enterprise_store is not None:
                billing_state = await ctr.enterprise_store.get_billing_state(org_id=org_id)
                lic_meta = await ctr.enterprise_store.get_offline_license(org_id=org_id)
        subscription: dict[str, Any] | None = None
        if ctr.hosted is not None:
            subscription = await ctr.hosted.describe(org_id=org_id)
            billing_state = str(subscription["billing_state"])
        lic_robots = (
            int(lic_meta["max_robots"])
            if isinstance(lic_meta, dict) and isinstance(lic_meta.get("max_robots"), int)
            else None
        )
        is_ent = ctr.settings.edition == "enterprise"
        return {
            "org_id": org_id,
            "edition": ctr.settings.edition,
            "installation_id": ctr.settings.installation_id,
            "deployment_mode": ctr.settings.deployment_mode,
            "billing_enabled": ctr.billing_port is not None,
            "billing_state": billing_state,
            "subscription": subscription,
            "four_eyes_enforced": is_ent,
            "offline_license_enabled": ctr.license_port is not None,
            "offline_license": lic_meta,
            "safety_exempt_actions": sorted(SAFETY_EXEMPT_ACTIONS),
            "quotas": {
                "orgs_limit": None if is_ent else ctr.settings.community_max_orgs,
                "workspaces": {
                    "used": len(workspaces),
                    "limit": None if is_ent else ctr.settings.community_max_workspaces_per_org,
                },
                "robots": {
                    "used": len(robots),
                    "limit": lic_robots if is_ent else ctr.settings.community_max_robots_per_org,
                },
                "users": {
                    "used": len(members),
                    "limit": None if is_ent else ctr.settings.community_max_users_per_org,
                },
                "retention_days": 365 if is_ent else 30,
            },
            "features": {
                "community_core": True,
                "four_eyes_approval": is_ent,
                "scim_2_0": is_ent,
                "ed25519_offline_license": is_ent and not ctr.settings.is_sensifai_hosted,
                "gatekeeper_billing": ctr.settings.is_sensifai_hosted,
            },
        }

    @app.get("/api/v1/orgs/{org_id}/enterprise/status")
    async def enterprise_status(
        org_id: str,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        _require_enterprise(ctr)
        billing_state = "active"
        lic_meta: dict[str, Any] | None = None
        if ctr.enterprise_store is not None:
            billing_state = await ctr.enterprise_store.get_billing_state(org_id=org_id)
            lic_meta = await ctr.enterprise_store.get_offline_license(org_id=org_id)
        return {
            "org_id": org_id,
            "edition": "enterprise",
            "installation_id": ctr.settings.installation_id,
            "four_eyes_enforced": True,
            "billing_state": billing_state,
            "offline_license": lic_meta,
        }

    @app.post("/api/v1/orgs/{org_id}/enterprise/license")
    async def install_enterprise_license(
        org_id: str,
        body: InstallLicenseBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        _require_enterprise(ctr)
        if ctr.settings.is_sensifai_hosted:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "LICENSE_NOT_USED_WHEN_HOSTED",
                    "message": "Sensifai-hosted organizations are billed through the Sensifai "
                    "Marketplace; offline licences are for self-hosted installations.",
                },
            )
        assert ctr.license_port is not None
        try:
            claims = ctr.license_port.verify_license(
                license_jws=body.license_jws,
                expected_installation_id=ctr.settings.installation_id,
            )
        except PermissionError as exc:
            raise HTTPException(
                status_code=403,
                detail={"code": "OFFLINE_LICENSE_INVALID", "message": str(exc)},
            ) from exc
        if claims.get("sub") != org_id:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "OFFLINE_LICENSE_INVALID",
                    "message": f"License sub={claims.get('sub')!r} does not match org {org_id!r}",
                },
            )
        if ctr.enterprise_store is not None:
            return await ctr.enterprise_store.save_offline_license(
                org_id=org_id,
                license_id=str(claims["jti"]),
                installation_id=str(claims["installation_id"]),
                expires_at=datetime.fromtimestamp(int(claims["exp"]), tz=UTC),
                features=[str(f) for f in claims.get("features", [])],
                raw_jws=body.license_jws.strip(),
            )
        return {"verified": True, "claims": claims}

    @app.get("/api/v1/orgs/{org_id}/subscription")
    async def org_subscription(
        org_id: str,
        refresh: bool = False,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.SITE_READ, target_org_id=org_id)
        if ctr.hosted is None:
            return {
                "deployment_mode": ctr.settings.deployment_mode,
                "edition": ctr.settings.edition,
                "has_subscription": None,
                "billing_state": "community_open_core"
                if ctr.settings.edition == "community"
                else "offline_license",
                "subscription": None,
                "marketplace_url": None,
            }
        # Forcing a fresh read is limited to people who manage the organization.
        force = refresh and principal.role in {OrgRole.OWNER, OrgRole.ADMIN}
        return await ctr.hosted.describe(org_id=org_id, force=force)

    @app.put("/api/v1/orgs/{org_id}/subscription/billing-owner")
    async def set_billing_owner(
        org_id: str,
        body: BillingOwnerBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        if ctr.hosted is None:
            raise HTTPException(status_code=409, detail="Billing owners exist only when hosted")
        if principal.role != OrgRole.OWNER:
            raise PermissionDeniedError("Only an owner can change who pays for the organization")
        members = await ctr.tenant_repo.list_org_members(org_id=org_id)
        target = next((m for m in members if m.user_id == body.user_id), None)
        if target is None or target.status != "active" or target.role != OrgRole.OWNER:
            raise HTTPException(
                status_code=422,
                detail="The billing owner must be an active owner of this organization",
            )
        await ctr.hosted.set_billing_owner(org_id=org_id, payer_logto_id=body.user_id)
        return await ctr.hosted.describe(org_id=org_id)

    @app.post("/api/v1/marketplace/webhooks")
    async def marketplace_webhook(request: Request) -> JSONResponse:
        """Sensifai Marketplace events (webhook.md). Authenticated by HMAC only."""
        billing = ctr.billing_port
        if ctr.hosted is None or billing is None or not getattr(billing, "webhook_secret", ""):
            return JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "code": "WEBHOOK_NOT_CONFIGURED",
                        "message": "Marketplace webhooks are only accepted by Sensifai-hosted "
                        "installations",
                    }
                },
            )
        assert ctr.identity_store is not None
        raw = await request.body()
        try:
            envelope = billing.verify_marketplace_webhook(  # type: ignore[attr-defined]
                raw_body=raw,
                signature_header=request.headers.get("sensifai-signature", ""),
                idempotency_key=request.headers.get("idempotency-key"),
            )
        except PermissionError as exc:
            return JSONResponse(
                status_code=401,
                content={"error": {"code": "WEBHOOK_SIGNATURE_INVALID", "message": str(exc)}},
            )
        except ValueError as exc:
            return JSONResponse(
                status_code=400,
                content={"error": {"code": "WEBHOOK_INVALID", "message": str(exc)}},
            )
        event_id = str(envelope["id"])
        is_new = await ctr.identity_store.record_webhook_event(
            event_id=event_id,
            event_type=str(envelope["event_type"]),
            payload_sha256=hashlib.sha256(raw).hexdigest(),
        )
        if not is_new:
            return JSONResponse({"outcome": "duplicate", "event_id": event_id})
        try:
            result = await ctr.hosted.apply_webhook(envelope)
        except Exception:
            await ctr.identity_store.finish_webhook_event(event_id=event_id, status="failed")
            logging.getLogger(__name__).exception("marketplace webhook %s failed", event_id)
            return JSONResponse(
                status_code=500,
                content={
                    "error": {"code": "WEBHOOK_PROCESSING_FAILED", "message": "Will be retried"}
                },
            )
        await ctr.identity_store.finish_webhook_event(event_id=event_id, status="processed")
        return JSONResponse({"event_id": event_id, **result})

    @app.post("/api/v1/orgs/{org_id}/enterprise/scim/users", status_code=201)
    async def enterprise_scim_sync_user(
        org_id: str,
        body: SCIMUserBody,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> dict[str, Any]:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.ORG_MANAGE, target_org_id=org_id)
        _require_enterprise(ctr)
        member = ctr.scim_directory.apply_scim_user_payload(
            org_id=org_id, scim_user=body.user
        )
        try:
            saved = await ctr.tenant_repo.add_org_member(member=member)
        except ConflictError:
            saved = await ctr.tenant_repo.update_org_member_role(
                org_id=org_id, user_id=member.user_id, new_role=member.role
            )
        return dict(saved.model_dump(mode="json"))

    @app.post("/api/v1/edge/sync")
    async def edge_sync(
        body: EdgeSyncBody,
        x_robotops_spiffe_uri: str | None = Header(default=None),
    ) -> dict[str, Any]:
        spiffe = x_robotops_spiffe_uri or (
            f"spiffe://robotops.sensifai/org/{body.org_id}/site/{body.site_id}/gw/{body.gateway_id}"
        )
        verify_spiffe_mtls_org(
            san_uri=spiffe, expected_org_id=body.org_id, expected_site_id=body.site_id
        )
        m_store = _mission_store()
        acked_seqs: list[int] = []
        for ev in body.events:
            idem = str(ev.get("idempotency_key", uuid.uuid4().hex))
            robot_id = str(ev.get("robot_id", ""))
            kind = str(ev.get("kind", "unknown"))
            payload = dict(ev.get("payload", {}))

            is_new = await m_store.record_edge_event_if_new(
                org_id=body.org_id,
                gateway_id=body.gateway_id,
                robot_id=robot_id,
                kind=kind,
                idempotency_key=idem,
                payload=payload,
            )
            ctr.received_edge_event_keys.add(f"{body.org_id}:{idem}")
            if "seq" in ev:
                acked_seqs.append(int(ev["seq"]))

            if robot_id:
                if kind == "robot.health":
                    try:
                        hlth = AdapterHealthResponse.model_validate(payload)
                        await ctr.registry.update_live_health(
                            org_id=body.org_id, robot_id=robot_id, health=hlth
                        )
                        await ctr.publish_event(
                            body.org_id,
                            "robot.health",
                            {"robot_id": robot_id, **payload},
                        )
                    except Exception as exc:
                        logging.getLogger(__name__).warning(
                            "Edge robot.health update ignored: %s", exc
                        )
                elif is_new and kind == "step.status":
                    try:
                        step_res = AdapterStepStatusResponse.model_validate(payload)
                        await ctr.mission_engine.apply_edge_step_result(
                            org_id=body.org_id, step_res=step_res
                        )
                    except Exception as exc:
                        logging.getLogger(__name__).warning(
                            "Edge step.status update ignored: %s", exc
                        )

        await ctr.registry.record_gateway_sync(
            org_id=body.org_id,
            site_id=body.site_id,
            gateway_id=body.gateway_id,
            spiffe_uri=spiffe,
            events_count=len(acked_seqs),
        )
        cmds = await m_store.claim_pending_edge_commands(
            org_id=body.org_id, gateway_id=body.gateway_id
        )
        cmds.extend(ctr.edge_command_queues.pop(body.gateway_id, []))
        return {"acked_seqs": acked_seqs, "commands": cmds}

    @app.get("/api/v1/orgs/{org_id}/events/stream")
    async def stream_events(
        org_id: str,
        once: bool = False,
        principal: AuthenticatedPrincipal = Depends(get_principal),  # noqa: B008
    ) -> StreamingResponse:
        assert_api_org_match(principal.org_id, org_id)
        require_permission(principal, permission=Permission.TELEMETRY_READ, target_org_id=org_id)
        channel = namespaced_sse_channel(org_id, "control")
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=128)
        ctr.sse_subscribers.setdefault(channel, []).append(queue)

        async def _gen() -> AsyncIterator[str]:
            try:
                yield f"data: {json.dumps({'channel': channel, 'kind': 'connected'})}\n\n"
                if once:
                    return
                while True:
                    try:
                        msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                        yield f"data: {msg}\n\n"
                    except TimeoutError:
                        yield f"data: {json.dumps({'channel': channel, 'kind': 'heartbeat'})}\n\n"
            finally:
                subs = ctr.sse_subscribers.get(channel, [])
                if queue in subs:
                    subs.remove(queue)

        return StreamingResponse(_gen(), media_type="text/event-stream")

    app.include_router(create_browser_auth_router(ctr))
    for router in extra_routers or []:
        app.include_router(router)

    return app
