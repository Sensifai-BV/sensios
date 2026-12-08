"""PostgreSQL 17 RLS-backed repositories for Organizations, IAM, and Audit Logs."""

from __future__ import annotations

from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from robotops.domain.errors import (
    ConflictError,
    CrossTenantAccessError,
    LastOwnerProtectionError,
    NotFoundError,
)
from robotops.domain.models import (
    AgentPrincipalRecord,
    OrganizationRecord,
    OrgMembershipRecord,
    OrgRole,
    SiteRecord,
    TeamMembershipRecord,
    TeamRecord,
    WorkspaceKind,
    WorkspaceRecord,
)
from robotops.iam.rbac import ensure_last_owner_preserved
from robotops.infrastructure.db import (
    raise_if_cross_tenant_db_error,
    tenant_transaction,
    unbound_transaction,
)
from robotops.infrastructure.models_orm import (
    AgentPrincipalORM,
    OrganizationORM,
    OrgMembershipORM,
    PolicyDecisionLogORM,
    SiteORM,
    TeamMembershipORM,
    TeamORM,
    WorkspaceORM,
)
from robotops_contracts import PolicyDecisionLog


def _handle_pg_write_error(exc: SQLAlchemyError) -> None:
    msg = str(exc)
    if "LAST_OWNER_PROTECTED" in msg or "P0001" in msg:
        raise LastOwnerProtectionError(
            "Database trigger blocked removal or demotion of final owner"
        ) from exc
    if "fk_" in msg or "foreign key constraint" in msg:
        raise CrossTenantAccessError(
            "Cross-tenant or missing foreign-key reference rejected by PostgreSQL"
        ) from exc
    raise_if_cross_tenant_db_error(exc)
    if isinstance(exc, IntegrityError):
        raise ConflictError(f"Unique/integrity constraint violation: {msg}") from exc
    if isinstance(exc, ProgrammingError):
        raise CrossTenantAccessError(f"Database permission/RLS denial: {msg}") from exc


class PgTenantOrgRepository:
    """TenantOrgRepositoryPort backed by PostgreSQL 17 FORCE ROW LEVEL SECURITY."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sf = session_factory

    async def count_total_organizations(self) -> int:
        async with self._sf() as session:
            row = (await session.execute(text("SELECT robotops_count_orgs()"))).one()
            return int(row[0])

    async def create_organization(
        self,
        *,
        org: OrganizationRecord,
        owner: OrgMembershipRecord,
    ) -> OrganizationRecord:
        if owner.org_id != org.org_id or owner.role != OrgRole.OWNER:
            raise ConflictError("Initial organization creator must hold owner role in same org")
        try:
            async with tenant_transaction(self._sf, org_id=org.org_id) as session:
                session.add(
                    OrganizationORM(
                        org_id=org.org_id,
                        slug=org.slug,
                        display_name=org.display_name,
                        edition=org.edition,
                        status=org.status,
                        created_at=org.created_at,
                    )
                )
                await session.flush()
                session.add(
                    OrgMembershipORM(
                        org_id=owner.org_id,
                        user_id=owner.user_id,
                        email=owner.email,
                        role=owner.role.value,
                        status=owner.status,
                        created_at=owner.created_at,
                    )
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise
        return org

    async def get_organization(self, *, org_id: str) -> OrganizationRecord | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = await session.get(OrganizationORM, org_id)
            if row is None:
                return None
            return OrganizationRecord(
                org_id=row.org_id,
                slug=row.slug,
                display_name=row.display_name,
                edition=row.edition,  # type: ignore[arg-type]
                status=row.status,  # type: ignore[arg-type]
                created_at=row.created_at,
            )

    async def create_workspace(self, *, workspace: WorkspaceRecord) -> WorkspaceRecord:
        try:
            async with tenant_transaction(self._sf, org_id=workspace.org_id) as session:
                session.add(
                    WorkspaceORM(
                        workspace_id=workspace.workspace_id,
                        org_id=workspace.org_id,
                        slug=workspace.slug,
                        kind=workspace.kind.value,
                        display_name=workspace.display_name,
                        created_at=workspace.created_at,
                    )
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise
        return workspace

    async def list_workspaces(self, *, org_id: str) -> list[WorkspaceRecord]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            rows = (
                await session.execute(select(WorkspaceORM).order_by(WorkspaceORM.created_at))
            ).scalars()
            return [
                WorkspaceRecord(
                    workspace_id=r.workspace_id,
                    org_id=r.org_id,
                    slug=r.slug,
                    kind=WorkspaceKind(r.kind),
                    display_name=r.display_name,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    async def create_site(self, *, site: SiteRecord) -> SiteRecord:
        try:
            async with tenant_transaction(self._sf, org_id=site.org_id) as session:
                session.add(
                    SiteORM(
                        site_id=site.site_id,
                        org_id=site.org_id,
                        workspace_id=site.workspace_id,
                        name=site.name,
                        timezone=site.timezone,
                        created_at=site.created_at,
                    )
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise
        return site

    async def list_sites(
        self, *, org_id: str, workspace_id: str | None = None
    ) -> list[SiteRecord]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            stmt = select(SiteORM).order_by(SiteORM.created_at)
            if workspace_id is not None:
                stmt = stmt.where(SiteORM.workspace_id == workspace_id)
            rows = (await session.execute(stmt)).scalars()
            return [
                SiteRecord(
                    site_id=r.site_id,
                    org_id=r.org_id,
                    workspace_id=r.workspace_id,
                    name=r.name,
                    timezone=r.timezone,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    async def create_team(self, *, team: TeamRecord) -> TeamRecord:
        try:
            async with tenant_transaction(self._sf, org_id=team.org_id) as session:
                session.add(
                    TeamORM(
                        team_id=team.team_id,
                        org_id=team.org_id,
                        name=team.name,
                        description=team.description,
                        created_at=team.created_at,
                    )
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise
        return team

    async def add_org_member(self, *, member: OrgMembershipRecord) -> OrgMembershipRecord:
        try:
            async with tenant_transaction(self._sf, org_id=member.org_id) as session:
                session.add(
                    OrgMembershipORM(
                        org_id=member.org_id,
                        user_id=member.user_id,
                        email=member.email,
                        role=member.role.value,
                        status=member.status,
                        created_at=member.created_at,
                    )
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise
        return member

    async def list_org_members(self, *, org_id: str) -> list[OrgMembershipRecord]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            rows = (
                await session.execute(
                    select(OrgMembershipORM)
                    .where(OrgMembershipORM.org_id == org_id)
                    .order_by(OrgMembershipORM.created_at.asc())
                )
            ).scalars()
            return [
                OrgMembershipRecord(
                    org_id=r.org_id,
                    user_id=r.user_id,
                    email=r.email,
                    role=OrgRole(r.role),
                    status=r.status,  # type: ignore[arg-type]
                    created_at=r.created_at,
                )
                for r in rows
            ]

    async def _list_active_owner_ids(
        self, session: AsyncSession, *, org_id: str
    ) -> list[str]:
        rows = (
            await session.execute(
                select(OrgMembershipORM.user_id).where(
                    OrgMembershipORM.org_id == org_id,
                    OrgMembershipORM.role == OrgRole.OWNER.value,
                    OrgMembershipORM.status == "active",
                )
            )
        ).scalars()
        return list(rows)

    async def update_org_member_role(
        self, *, org_id: str, user_id: str, new_role: OrgRole
    ) -> OrgMembershipRecord:
        try:
            async with tenant_transaction(self._sf, org_id=org_id) as session:
                owners = await self._list_active_owner_ids(session, org_id=org_id)
                ensure_last_owner_preserved(
                    active_owner_ids=owners, target_user_id=user_id, new_role=new_role
                )
                row = await session.get(OrgMembershipORM, (org_id, user_id))
                if row is None:
                    raise NotFoundError(f"Membership not found for user={user_id!r}")
                row.role = new_role.value
                await session.flush()
                return OrgMembershipRecord(
                    org_id=row.org_id,
                    user_id=row.user_id,
                    email=row.email,
                    role=OrgRole(row.role),
                    status=row.status,  # type: ignore[arg-type]
                    created_at=row.created_at,
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise

    async def remove_org_member(self, *, org_id: str, user_id: str) -> None:
        try:
            async with tenant_transaction(self._sf, org_id=org_id) as session:
                owners = await self._list_active_owner_ids(session, org_id=org_id)
                ensure_last_owner_preserved(
                    active_owner_ids=owners, target_user_id=user_id, new_role=None
                )
                res = await session.execute(
                    delete(OrgMembershipORM).where(
                        OrgMembershipORM.org_id == org_id,
                        OrgMembershipORM.user_id == user_id,
                    )
                )
                if (res.rowcount or 0) == 0:  # type: ignore[attr-defined]
                    raise NotFoundError(f"Membership not found for user={user_id!r}")
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise

    async def add_team_member(
        self, *, membership: TeamMembershipRecord
    ) -> TeamMembershipRecord:
        try:
            async with tenant_transaction(self._sf, org_id=membership.org_id) as session:
                session.add(
                    TeamMembershipORM(
                        team_id=membership.team_id,
                        org_id=membership.org_id,
                        user_id=membership.user_id,
                        created_at=membership.created_at,
                    )
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise
        return membership

    async def create_agent_principal(
        self, *, agent: AgentPrincipalRecord
    ) -> AgentPrincipalRecord:
        try:
            async with tenant_transaction(self._sf, org_id=agent.org_id) as session:
                session.add(
                    AgentPrincipalORM(
                        agent_id=agent.agent_id,
                        org_id=agent.org_id,
                        delegated_user_id=agent.delegated_user_id,
                        display_name=agent.display_name,
                        role_scope=agent.role_scope.value,
                        allowed_workspace_ids=list(agent.allowed_workspace_ids),
                        allowed_site_ids=list(agent.allowed_site_ids),
                        allowed_capabilities=list(agent.allowed_capabilities),
                        max_risk_class=agent.max_risk_class.value,
                        revoked=agent.revoked,
                        created_at=agent.created_at,
                    )
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise
        return agent

    async def get_agent_principal(
        self, *, org_id: str, agent_id: str
    ) -> AgentPrincipalRecord | None:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = await session.get(AgentPrincipalORM, agent_id)
            if row is None:
                return None
            return AgentPrincipalRecord(
                agent_id=row.agent_id,
                org_id=row.org_id,
                delegated_user_id=row.delegated_user_id,
                display_name=row.display_name,
                role_scope=OrgRole(row.role_scope),
                allowed_workspace_ids=list(row.allowed_workspace_ids),
                allowed_site_ids=list(row.allowed_site_ids),
                allowed_capabilities=list(row.allowed_capabilities),
                max_risk_class=row.max_risk_class,  # type: ignore[arg-type]
                revoked=row.revoked,
                created_at=row.created_at,
            )

    async def count_org_workspaces(self, *, org_id: str) -> int:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            cnt = await session.scalar(select(func.count()).select_from(WorkspaceORM))
            return int(cnt or 0)

    async def list_user_organizations(self, *, user_id: str) -> list[OrganizationRecord]:
        async with unbound_transaction(self._sf) as session:
            rows = (
                await session.execute(
                    text(
                        "SELECT org_id, slug, display_name, edition, status, created_at "
                        "FROM robotops_list_user_orgs(:uid)"
                    ),
                    {"uid": user_id},
                )
            ).mappings()
            return [
                OrganizationRecord(
                    org_id=str(r["org_id"]),
                    slug=str(r["slug"]),
                    display_name=str(r["display_name"]),
                    edition=str(r["edition"]),  # type: ignore[arg-type]
                    status=str(r["status"]),  # type: ignore[arg-type]
                    created_at=r["created_at"],
                )
                for r in rows
            ]

    async def list_teams(self, *, org_id: str) -> list[TeamRecord]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            rows = (await session.execute(select(TeamORM))).scalars()
            return [
                TeamRecord(
                    team_id=r.team_id,
                    org_id=r.org_id,
                    name=r.name,
                    description=r.description,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    async def list_agents(self, *, org_id: str) -> list[AgentPrincipalRecord]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            rows = (await session.execute(select(AgentPrincipalORM))).scalars()
            return [
                AgentPrincipalRecord(
                    agent_id=r.agent_id,
                    org_id=r.org_id,
                    delegated_user_id=r.delegated_user_id,
                    display_name=r.display_name,
                    role_scope=OrgRole(r.role_scope),
                    allowed_workspace_ids=list(r.allowed_workspace_ids),
                    allowed_site_ids=list(r.allowed_site_ids),
                    allowed_capabilities=list(r.allowed_capabilities),
                    max_risk_class=r.max_risk_class,  # type: ignore[arg-type]
                    revoked=r.revoked,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    async def revoke_agent_principal(
        self, *, org_id: str, agent_id: str
    ) -> AgentPrincipalRecord:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(AgentPrincipalORM).where(AgentPrincipalORM.agent_id == agent_id)
                )
            ).scalar_one_or_none()
            if row is None:
                raise NotFoundError(f"Agent {agent_id!r} not found")
            row.revoked = True
            await session.flush()
            return AgentPrincipalRecord(
                agent_id=row.agent_id,
                org_id=row.org_id,
                delegated_user_id=row.delegated_user_id,
                display_name=row.display_name,
                role_scope=OrgRole(row.role_scope),
                allowed_workspace_ids=list(row.allowed_workspace_ids),
                allowed_site_ids=list(row.allowed_site_ids),
                allowed_capabilities=list(row.allowed_capabilities),
                max_risk_class=row.max_risk_class,  # type: ignore[arg-type]
                revoked=row.revoked,
                created_at=row.created_at,
            )


class PgAuditChainRepository:
    """Append-only PolicyDecisionLog store enforcing per-org SHA-256 hash chaining."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sf = session_factory

    async def append_decision(self, *, entry: PolicyDecisionLog) -> PolicyDecisionLog:
        try:
            async with tenant_transaction(self._sf, org_id=entry.org_id) as session:
                session.add(
                    PolicyDecisionLogORM(
                        decision_id=entry.decision_id,
                        org_id=entry.org_id,
                        workspace_id=entry.workspace_id,
                        site_id=entry.site_id,
                        robot_id=entry.robot_id,
                        occurred_at=entry.occurred_at,
                        trace_id=entry.trace_id,
                        entry_sha256=entry.entry_sha256,
                        prev_audit_sha256=entry.prev_audit_sha256,
                        payload_json=entry.model_dump(mode="json"),
                    )
                )
        except SQLAlchemyError as exc:
            _handle_pg_write_error(exc)
            raise
        return entry

    async def get_latest_hash(self, *, org_id: str) -> str:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            row = (
                await session.execute(
                    select(PolicyDecisionLogORM.entry_sha256)
                    .order_by(
                        PolicyDecisionLogORM.seq.desc(),
                        PolicyDecisionLogORM.occurred_at.desc(),
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            return str(row) if row else "0" * 64

    async def list_decisions(
        self, *, org_id: str, limit: int = 100
    ) -> list[PolicyDecisionLog]:
        async with tenant_transaction(self._sf, org_id=org_id) as session:
            rows = (
                await session.execute(
                    select(PolicyDecisionLogORM)
                    .order_by(
                        PolicyDecisionLogORM.seq.asc(),
                        PolicyDecisionLogORM.occurred_at.asc(),
                    )
                    .limit(limit)
                )
            ).scalars()
            return [PolicyDecisionLog.model_validate(r.payload_json) for r in rows]

    async def verify_org_chain(self, *, org_id: str) -> tuple[bool, int]:
        entries = await self.list_decisions(org_id=org_id, limit=10000)
        prev = "0" * 64
        for entry in entries:
            if not entry.verify_hash() or entry.prev_audit_sha256 != prev:
                return False, len(entries)
            prev = entry.entry_sha256
        return True, len(entries)
