"""SQLAlchemy ORM tables aligned with Alembic 0001_initial_multi_tenant_rls."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    FetchedValue,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarative class for RobotOps Control Plane ORM models."""


class OrganizationORM(Base):
    __tablename__ = "organizations"

    org_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    edition: Mapped[str] = mapped_column(String(24), nullable=False, default="community")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class WorkspaceORM(Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        UniqueConstraint("org_id", "slug", name="uq_workspaces_org_slug"),
        UniqueConstraint("org_id", "workspace_id", name="uq_workspaces_org_ws"),
    )

    workspace_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("organizations.org_id", ondelete="CASCADE"), nullable=False
    )
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SiteORM(Base):
    __tablename__ = "sites"
    __table_args__ = (
        UniqueConstraint("org_id", "site_id", name="uq_sites_org_site"),
        ForeignKeyConstraint(
            ["org_id", "workspace_id"],
            ["workspaces.org_id", "workspaces.workspace_id"],
            ondelete="CASCADE",
            name="fk_sites_same_org_workspace",
        ),
    )

    site_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workspace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TeamORM(Base):
    __tablename__ = "teams"
    __table_args__ = (
        UniqueConstraint("org_id", "name", name="uq_teams_org_name"),
        UniqueConstraint("org_id", "team_id", name="uq_teams_org_team"),
    )

    team_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("organizations.org_id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OrgMembershipORM(Base):
    __tablename__ = "org_memberships"
    __table_args__ = (PrimaryKeyConstraint("org_id", "user_id"),)

    org_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("organizations.org_id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    email: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TeamMembershipORM(Base):
    __tablename__ = "team_memberships"
    __table_args__ = (
        PrimaryKeyConstraint("team_id", "user_id"),
        ForeignKeyConstraint(
            ["org_id", "team_id"],
            ["teams.org_id", "teams.team_id"],
            ondelete="CASCADE",
            name="fk_team_members_same_org_team",
        ),
        ForeignKeyConstraint(
            ["org_id", "user_id"],
            ["org_memberships.org_id", "org_memberships.user_id"],
            ondelete="CASCADE",
            name="fk_team_members_same_org_user",
        ),
    )

    team_id: Mapped[str] = mapped_column(String(64), nullable=False)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AgentPrincipalORM(Base):
    __tablename__ = "agent_principals"

    agent_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("organizations.org_id", ondelete="CASCADE"), nullable=False
    )
    delegated_user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role_scope: Mapped[str] = mapped_column(String(24), nullable=False)
    allowed_workspace_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    allowed_site_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    allowed_capabilities: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    max_risk_class: Mapped[str] = mapped_column(String(32), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RobotORM(Base):
    __tablename__ = "robots"
    __table_args__ = (
        UniqueConstraint("org_id", "robot_id", name="uq_robots_org_robot"),
        ForeignKeyConstraint(
            ["org_id", "site_id"],
            ["sites.org_id", "sites.site_id"],
            ondelete="CASCADE",
            name="fk_robots_same_org_site",
        ),
    )

    robot_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workspace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    site_id: Mapped[str] = mapped_column(String(64), nullable=False)
    gateway_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    middleware: Mapped[str] = mapped_column(String(32), nullable=False)
    connection_state: Mapped[str] = mapped_column(String(32), nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    active_lease_owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    freshness_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    canonical_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    adapter_url: Mapped[str | None] = mapped_column(String(256), nullable=True)
    last_health_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MissionORM(Base):
    __tablename__ = "missions"
    __table_args__ = (
        UniqueConstraint("org_id", "idempotency_key", name="uq_missions_org_idem"),
        UniqueConstraint("org_id", "mission_id", name="uq_missions_org_mission"),
        ForeignKeyConstraint(
            ["org_id", "robot_id"],
            ["robots.org_id", "robots.robot_id"],
            ondelete="CASCADE",
            name="fk_missions_same_org_robot",
        ),
    )

    mission_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workspace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    site_id: Mapped[str] = mapped_column(String(64), nullable=False)
    robot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_class: Mapped[str] = mapped_column(String(32), nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    fencing_token: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    step_correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    audit_hash_tail: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    reconciliation_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    spec_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    evidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    approval_digest_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ApprovalORM(Base):
    __tablename__ = "approvals"
    __table_args__ = (
        UniqueConstraint("org_id", "nonce", name="uq_approvals_org_nonce"),
        ForeignKeyConstraint(
            ["org_id", "mission_id"],
            ["missions.org_id", "missions.mission_id"],
            ondelete="CASCADE",
            name="fk_approvals_same_org_mission",
        ),
    )

    approval_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    mission_id: Mapped[str] = mapped_column(String(64), nullable=False)
    robot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    nonce: Mapped[str] = mapped_column(String(64), nullable=False)
    digest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PolicyDecisionLogORM(Base):
    __tablename__ = "policy_decision_logs"

    decision_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workspace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    site_id: Mapped[str] = mapped_column(String(64), nullable=False)
    robot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    trace_id: Mapped[str] = mapped_column(String(128), nullable=False)
    entry_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    prev_audit_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    seq: Mapped[int] = mapped_column(
        BigInteger, server_default=FetchedValue(), nullable=False
    )


class EdgeGatewayORM(Base):
    __tablename__ = "edge_gateways"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "site_id"],
            ["sites.org_id", "sites.site_id"],
            ondelete="CASCADE",
            name="fk_edge_gw_same_org_site",
        ),
    )

    gateway_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    site_id: Mapped[str] = mapped_column(String(64), nullable=False)
    spiffe_uri: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="offline")
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    pending_outbox_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UsageOutboxORM(Base):
    __tablename__ = "usage_outbox"
    __table_args__ = (
        UniqueConstraint("org_id", "idempotency_key", name="uq_usage_outbox_org_idem"),
    )

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    meter: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_retry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BillingEntitlementORM(Base):
    __tablename__ = "billing_entitlements"

    org_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("organizations.org_id", ondelete="CASCADE"), primary_key=True
    )
    plan_code: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    grace_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OfflineLicenseORM(Base):
    __tablename__ = "offline_licenses"

    license_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("organizations.org_id", ondelete="CASCADE"), nullable=False
    )
    installation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    features_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    raw_jws: Mapped[str] = mapped_column(Text, nullable=False)
    installed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TelemetryArtifactORM(Base):
    __tablename__ = "telemetry_artifacts"

    artifact_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workspace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    site_id: Mapped[str] = mapped_column(String(64), nullable=False)
    robot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    mission_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    storage_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    message_count: Mapped[int] = mapped_column(Integer, nullable=False)
    topic: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SimRunORM(Base):
    __tablename__ = "sim_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    robot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    scenario_id: Mapped[str] = mapped_column(String(64), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    steps_executed: Mapped[int] = mapped_column(Integer, nullable=False)
    sim_time_s: Mapped[float] = mapped_column(Float, nullable=False)
    final_pose: Mapped[list[float]] = mapped_column(JSONB, nullable=False)
    mcap_artifact_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mcap_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EdgeCommandQueueORM(Base):
    __tablename__ = "edge_command_queue"

    command_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    gateway_id: Mapped[str] = mapped_column(String(64), nullable=False)
    robot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    mission_id: Mapped[str] = mapped_column(String(64), nullable=False)
    step_correlation_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False)
    command_kind: Mapped[str] = mapped_column(String(24), nullable=False, default="execute")
    envelope_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EdgeReceivedEventORM(Base):
    __tablename__ = "edge_received_events"
    __table_args__ = (PrimaryKeyConstraint("org_id", "idempotency_key"),)

    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(256), nullable=False)
    gateway_id: Mapped[str] = mapped_column(String(64), nullable=False)
    robot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
