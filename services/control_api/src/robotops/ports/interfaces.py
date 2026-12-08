"""Hexagonal architecture port definitions separating Community Core from extensions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, runtime_checkable

from robotops.domain.billing import BillingProfile
from robotops.domain.models import (
    AgentPrincipalRecord,
    AuthenticatedPrincipal,
    OrganizationRecord,
    OrgMembershipRecord,
    OrgRole,
    SiteRecord,
    TeamMembershipRecord,
    TeamRecord,
    WorkspaceKind,
    WorkspaceRecord,
)
from robotops.iam.browser_login import LoginAttempt
from robotops_contracts import (
    AdapterCancelResponse,
    AdapterExecuteRequest,
    AdapterHealthResponse,
    AdapterStepStatusResponse,
    ApprovalRequest,
    CanonicalRobot,
    EvidenceBundle,
    MissionSpec,
    MissionState,
    PolicyDecisionLog,
    RiskClass,
)


@runtime_checkable
class IdentityVerifierPort(Protocol):
    """Provider-agnostic OIDC / JWT / token verifier port (Keycloak, Logto, or OIDC)."""

    async def verify_bearer_token(self, token: str) -> AuthenticatedPrincipal: ...


@runtime_checkable
class TenantOrgRepositoryPort(Protocol):
    """Tenant-scoped storage contract protected by DB RLS + domain checks."""

    async def count_total_organizations(self) -> int: ...

    async def create_organization(
        self,
        *,
        org: OrganizationRecord,
        owner: OrgMembershipRecord,
    ) -> OrganizationRecord: ...

    async def get_organization(self, *, org_id: str) -> OrganizationRecord | None: ...

    async def list_user_organizations(self, *, user_id: str) -> list[OrganizationRecord]: ...

    async def create_workspace(self, *, workspace: WorkspaceRecord) -> WorkspaceRecord: ...

    async def list_workspaces(self, *, org_id: str) -> list[WorkspaceRecord]: ...

    async def create_site(self, *, site: SiteRecord) -> SiteRecord: ...

    async def list_sites(
        self, *, org_id: str, workspace_id: str | None = None
    ) -> list[SiteRecord]: ...

    async def create_team(self, *, team: TeamRecord) -> TeamRecord: ...

    async def list_teams(self, *, org_id: str) -> list[TeamRecord]: ...

    async def add_org_member(self, *, member: OrgMembershipRecord) -> OrgMembershipRecord: ...

    async def list_org_members(self, *, org_id: str) -> list[OrgMembershipRecord]: ...

    async def update_org_member_role(
        self, *, org_id: str, user_id: str, new_role: OrgRole
    ) -> OrgMembershipRecord: ...

    async def remove_org_member(self, *, org_id: str, user_id: str) -> None: ...

    async def add_team_member(
        self, *, membership: TeamMembershipRecord
    ) -> TeamMembershipRecord: ...

    async def create_agent_principal(
        self, *, agent: AgentPrincipalRecord
    ) -> AgentPrincipalRecord: ...

    async def get_agent_principal(
        self, *, org_id: str, agent_id: str
    ) -> AgentPrincipalRecord | None: ...

    async def list_agents(self, *, org_id: str) -> list[AgentPrincipalRecord]: ...

    async def revoke_agent_principal(
        self, *, org_id: str, agent_id: str
    ) -> AgentPrincipalRecord: ...


@runtime_checkable
class AuditChainPort(Protocol):
    """Append-only tamper-evident audit logger scoped per organization."""

    async def append_decision(self, *, entry: PolicyDecisionLog) -> PolicyDecisionLog: ...

    async def get_latest_hash(self, *, org_id: str) -> str: ...

    async def verify_org_chain(self, *, org_id: str) -> tuple[bool, int]: ...

    async def list_decisions(
        self, *, org_id: str, limit: int = 100
    ) -> list[PolicyDecisionLog]: ...


@runtime_checkable
class EntitlementQuotaPort(Protocol):
    """Edition-aware quota gate guaranteeing safety operations are NEVER blocked."""

    def is_safety_exempt_action(self, action: str) -> bool: ...

    async def assert_quota_allows(
        self,
        *,
        org_id: str,
        resource: Literal["orgs", "workspaces", "robots", "users", "retention_days"],
        current_count: int,
        action: str = "admin.create",
    ) -> None: ...


@runtime_checkable
class ApprovalPolicyPort(Protocol):
    """Pluggable approval policy (Community default vs Enterprise 4-eyes enforcement)."""

    def validate_approval_actor(
        self,
        *,
        creator_id: str,
        approver_id: str,
        risk_class: RiskClass,
    ) -> None: ...


@runtime_checkable
class BillingPort(Protocol):
    """Anti-corruption billing port for usage outbox & commercial entitlement state."""

    async def enqueue_usage_event(
        self,
        *,
        org_id: str,
        meter: str,
        quantity: float,
        idempotency_key: str,
        occurred_at: datetime,
        metadata: dict[str, Any] | None = None,
    ) -> str: ...

    async def get_entitlement_state(
        self, *, org_id: str
    ) -> Literal["active", "grace", "readonly_non_safety"]: ...


@runtime_checkable
class OfflineLicensePort(Protocol):
    """Ed25519 offline air-gapped license challenge and verification port."""

    def build_challenge(self, *, installation_id: str, cluster_fingerprint: str) -> str: ...

    def verify_license(self, *, license_jws: str, expected_installation_id: str) -> dict[str, Any]:
        ...


@runtime_checkable
class AdapterTransportPort(Protocol):
    """Unified outbound adapter contract shared by ROS 2, ROS 1, VDA 5050, and Sim."""

    async def probe_health(self, *, robot: CanonicalRobot) -> AdapterHealthResponse: ...

    async def execute_step(
        self, *, robot: CanonicalRobot, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse: ...

    async def get_step_status(
        self, *, robot: CanonicalRobot, correlation_id: str
    ) -> AdapterStepStatusResponse: ...

    async def cancel_step(
        self, *, robot: CanonicalRobot, correlation_id: str, reason: str
    ) -> AdapterCancelResponse: ...


@dataclass
class PersistedMission:
    """Authoritative mission snapshot serialized between engines and storage ports."""

    spec: MissionSpec
    spec_hash: str
    risk_class: RiskClass
    created_by: str
    state: MissionState
    approval: ApprovalRequest | None = None
    fencing_token: int | None = None
    step_correlation_id: str | None = None
    evidence: EvidenceBundle | None = None
    audit_hash_tail: str = "0" * 64
    reconciliation_required: bool = False
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@runtime_checkable
class RobotRegistryStorePort(Protocol):
    """Persistent robot catalog, health snapshot, fencing lease & gateway store."""

    async def upsert_robot(
        self, *, robot: CanonicalRobot, adapter_url: str | None = None
    ) -> CanonicalRobot: ...

    async def get_robot(self, *, org_id: str, robot_id: str) -> CanonicalRobot | None: ...

    async def list_robots(
        self, *, org_id: str, workspace_id: str | None = None, site_id: str | None = None
    ) -> list[CanonicalRobot]: ...

    async def get_adapter_url(self, *, org_id: str, robot_id: str) -> str | None: ...

    async def set_adapter_url(
        self, *, org_id: str, robot_id: str, adapter_url: str
    ) -> None: ...

    async def save_health(
        self,
        *,
        org_id: str,
        robot_id: str,
        health: AdapterHealthResponse,
        updated_robot: CanonicalRobot,
    ) -> CanonicalRobot: ...

    async def get_health(
        self, *, org_id: str, robot_id: str
    ) -> AdapterHealthResponse | None: ...

    async def acquire_lease(
        self, *, org_id: str, robot_id: str, holder_mission_id: str
    ) -> int: ...

    async def advance_fencing_token(self, *, org_id: str, robot_id: str) -> int: ...

    async def release_lease(
        self, *, org_id: str, robot_id: str, holder_mission_id: str
    ) -> None: ...

    async def get_fencing_token(self, *, org_id: str, robot_id: str) -> int: ...

    async def get_active_lease_holder(
        self, *, org_id: str, robot_id: str
    ) -> str | None: ...

    async def record_gateway_sync(
        self,
        *,
        org_id: str,
        site_id: str,
        gateway_id: str,
        spiffe_uri: str,
        events_count: int,
    ) -> dict[str, Any]: ...

    async def list_gateways(self, *, org_id: str) -> list[dict[str, Any]]: ...


@runtime_checkable
class MissionOpsStorePort(Protocol):
    """Persistent mission, approval nonce, edge queue, telemetry & sim storage port."""

    async def create_mission(
        self, *, mission: PersistedMission
    ) -> tuple[PersistedMission, bool]: ...

    async def get_mission(
        self, *, org_id: str, mission_id: str
    ) -> PersistedMission | None: ...

    async def find_mission_by_correlation(
        self, *, org_id: str, step_correlation_id: str
    ) -> PersistedMission | None: ...

    async def list_missions(
        self,
        *,
        org_id: str,
        workspace_id: str | None = None,
        site_id: str | None = None,
    ) -> list[PersistedMission]: ...

    async def save_mission(self, *, mission: PersistedMission) -> PersistedMission: ...

    async def is_nonce_consumed(self, *, org_id: str, nonce: str) -> bool: ...

    async def consume_approval_nonce(
        self, *, org_id: str, approval_id: str, nonce: str
    ) -> None: ...

    async def enqueue_edge_command(
        self,
        *,
        org_id: str,
        gateway_id: str,
        robot_id: str,
        mission_id: str,
        step_correlation_id: str,
        fencing_token: int,
        command_kind: str,
        envelope: dict[str, Any],
    ) -> str: ...

    async def claim_pending_edge_commands(
        self, *, org_id: str, gateway_id: str, limit: int = 20
    ) -> list[dict[str, Any]]: ...

    async def complete_edge_command(
        self,
        *,
        org_id: str,
        step_correlation_id: str,
        status: str,
        result_json: dict[str, Any],
    ) -> None: ...

    async def record_edge_event_if_new(
        self,
        *,
        org_id: str,
        gateway_id: str,
        robot_id: str,
        kind: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> bool: ...

    async def record_telemetry_artifact(
        self, *, org_id: str, artifact: dict[str, Any]
    ) -> dict[str, Any]: ...

    async def list_telemetry_artifacts(
        self, *, org_id: str, robot_id: str | None = None, mission_id: str | None = None
    ) -> list[dict[str, Any]]: ...

    async def record_sim_run(
        self, *, org_id: str, run: dict[str, Any]
    ) -> dict[str, Any]: ...

    async def list_sim_runs(self, *, org_id: str) -> list[dict[str, Any]]: ...


@runtime_checkable
class EnterpriseOpsStorePort(Protocol):
    """Persistent Enterprise billing, outbox, and offline license storage port."""

    async def set_billing_state(
        self, *, org_id: str, state: Literal["active", "grace", "readonly_non_safety"]
    ) -> None: ...

    async def get_billing_state(
        self, *, org_id: str
    ) -> Literal["active", "grace", "readonly_non_safety"]: ...

    async def save_offline_license(
        self,
        *,
        org_id: str,
        license_id: str,
        installation_id: str,
        expires_at: datetime,
        features: list[str],
        raw_jws: str,
    ) -> dict[str, Any]: ...

    async def get_offline_license(self, *, org_id: str) -> dict[str, Any] | None: ...


@dataclass(frozen=True)
class BrowserSession:
    """Server-side browser session; the cookie only carries a signed reference to its id."""

    session_id: str
    issuer: str
    subject: str
    email: str | None
    name: str | None
    created_at: datetime
    expires_at: datetime


@runtime_checkable
class IdentityStorePort(Protocol):
    """Sign-in attempts, browser sessions, invitations and hosted billing profiles."""

    async def save_login_attempt(self, *, attempt: LoginAttempt) -> None: ...

    async def consume_login_attempt(
        self, *, state: str, max_age_s: int
    ) -> LoginAttempt | None: ...

    async def create_session(self, *, session: BrowserSession) -> None: ...

    async def get_session(self, *, session_id: str) -> BrowserSession | None: ...

    async def delete_session(self, *, session_id: str) -> None: ...

    async def claim_invitations(self, *, subject: str, email: str) -> list[str]: ...

    async def get_billing_profile(self, *, org_id: str) -> BillingProfile | None: ...

    async def save_billing_profile(self, *, profile: BillingProfile) -> None: ...

    async def orgs_for_payer(self, *, payer_logto_id: str) -> list[str]: ...

    async def record_webhook_event(
        self, *, event_id: str, event_type: str, payload_sha256: str
    ) -> bool: ...

    async def finish_webhook_event(self, *, event_id: str, status: str) -> None: ...


def default_workspace_kinds() -> tuple[WorkspaceKind, ...]:
    return (WorkspaceKind.PROD, WorkspaceKind.STG, WorkspaceKind.SIM)
