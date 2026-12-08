"""B2B Organization, Workspace, Site, Team, IAM, and Principal domain models."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from robotops_contracts import RiskClass


class OrgRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    OPERATOR = "operator"
    REVIEWER = "reviewer"
    VIEWER = "viewer"
    AUDITOR = "auditor"


class PrincipalKind(StrEnum):
    USER = "user"
    SERVICE_ACCOUNT = "service_account"
    AI_AGENT = "ai_agent"


class WorkspaceKind(StrEnum):
    PROD = "prod"
    STG = "stg"
    SIM = "sim"


class Permission(StrEnum):
    ORG_MANAGE = "org:manage"
    TEAM_MANAGE = "team:manage"
    SITE_READ = "site:read"
    SITE_WRITE = "site:write"
    ROBOT_READ = "robot:read"
    ROBOT_DISPATCH = "robot:dispatch"
    ROBOT_ESTOP = "robot:estop"
    MISSION_CREATE = "mission:create"
    MISSION_APPROVE = "mission:approve"
    MISSION_CANCEL = "mission:cancel"
    MISSION_RECONCILE = "mission:reconcile"
    AUDIT_READ = "audit:read"
    BILLING_MANAGE = "billing:manage"
    DEPLOYMENT_MANAGE = "deployment:manage"
    SIM_RUN = "sim:run"
    TELEMETRY_READ = "telemetry:read"


class OrganizationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str = Field(min_length=2, max_length=64)
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    display_name: str = Field(min_length=1, max_length=120)
    edition: Literal["community", "enterprise"] = "community"
    status: Literal["active", "suspended"] = "active"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class WorkspaceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    workspace_id: str = Field(min_length=2, max_length=64)
    org_id: str = Field(min_length=2, max_length=64)
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    kind: WorkspaceKind
    display_name: str = Field(min_length=1, max_length=120)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SiteRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    site_id: str = Field(min_length=2, max_length=64)
    org_id: str = Field(min_length=2, max_length=64)
    workspace_id: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TeamRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    team_id: str = Field(min_length=2, max_length=64)
    org_id: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=512)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class OrgMembershipRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str = Field(min_length=2, max_length=64)
    user_id: str = Field(min_length=1, max_length=128)
    email: str = Field(min_length=3, max_length=256)
    role: OrgRole
    status: Literal["active", "invited", "suspended"] = "active"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TeamMembershipRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    team_id: str = Field(min_length=2, max_length=64)
    org_id: str = Field(min_length=2, max_length=64)
    user_id: str = Field(min_length=1, max_length=128)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AgentPrincipalRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    agent_id: str = Field(min_length=2, max_length=64)
    org_id: str = Field(min_length=2, max_length=64)
    delegated_user_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)
    role_scope: OrgRole = OrgRole.OPERATOR
    allowed_workspace_ids: list[str] = Field(default_factory=list)
    allowed_site_ids: list[str] = Field(default_factory=list)
    allowed_capabilities: list[str] = Field(default_factory=list)
    max_risk_class: RiskClass = RiskClass.READ
    revoked: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AuthenticatedPrincipal(BaseModel):
    """Normalized principal extracted from OIDC JWT, mTLS workload cert, or scoped agent."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    sub: str = Field(min_length=1, max_length=256)
    org_id: str = Field(min_length=2, max_length=64)
    kind: PrincipalKind
    role: OrgRole
    email: str | None = None
    delegated_user_id: str | None = None
    agent_id: str | None = None
    allowed_workspace_ids: frozenset[str] = Field(default_factory=frozenset)
    allowed_site_ids: frozenset[str] = Field(default_factory=frozenset)
    allowed_capabilities: frozenset[str] = Field(default_factory=frozenset)
    max_risk_class: RiskClass = RiskClass.DESTRUCTIVE
    issuer: str = "internal"
    audience: str = "robotops-api"
    token_jti: str | None = None
    delegated_role: OrgRole | None = None
