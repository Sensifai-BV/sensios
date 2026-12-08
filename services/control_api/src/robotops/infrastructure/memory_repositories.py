"""In-memory tenant/org and audit repositories matching PgTenantOrgRepository ports 1:1."""

from __future__ import annotations

from robotops.domain.errors import ConflictError, CrossTenantAccessError, NotFoundError
from robotops.domain.models import (
    AgentPrincipalRecord,
    OrganizationRecord,
    OrgMembershipRecord,
    OrgRole,
    SiteRecord,
    TeamMembershipRecord,
    TeamRecord,
    WorkspaceRecord,
)
from robotops.iam.rbac import ensure_last_owner_preserved
from robotops_contracts import PolicyDecisionLog


class InMemoryTenantOrgRepository:
    """In-memory TenantOrgRepositoryPort preserving identical Last-Owner & FK isolation."""

    def __init__(self) -> None:
        self.orgs: dict[str, OrganizationRecord] = {}
        self.workspaces: dict[str, WorkspaceRecord] = {}
        self.sites: dict[str, SiteRecord] = {}
        self.teams: dict[str, TeamRecord] = {}
        self.org_members: dict[tuple[str, str], OrgMembershipRecord] = {}
        self.team_members: dict[tuple[str, str], TeamMembershipRecord] = {}
        self.agents: dict[tuple[str, str], AgentPrincipalRecord] = {}

    async def count_total_organizations(self) -> int:
        return len(self.orgs)

    async def create_organization(
        self, *, org: OrganizationRecord, owner: OrgMembershipRecord
    ) -> OrganizationRecord:
        if any(o.slug == org.slug for o in self.orgs.values()) or org.org_id in self.orgs:
            raise ConflictError(f"Organization {org.org_id!r}/{org.slug!r} already exists")
        if owner.org_id != org.org_id or owner.role != OrgRole.OWNER:
            raise ConflictError("Creator must hold owner role in new organization")
        self.orgs[org.org_id] = org
        self.org_members[(org.org_id, owner.user_id)] = owner
        return org

    async def get_organization(self, *, org_id: str) -> OrganizationRecord | None:
        return self.orgs.get(org_id)

    async def list_user_organizations(self, *, user_id: str) -> list[OrganizationRecord]:
        org_ids = {
            org_id
            for (org_id, uid), mem in self.org_members.items()
            if uid == user_id and mem.status == "active"
        }
        return [o for oid, o in self.orgs.items() if oid in org_ids]

    async def create_workspace(self, *, workspace: WorkspaceRecord) -> WorkspaceRecord:
        if workspace.org_id not in self.orgs:
            raise NotFoundError(f"Organization {workspace.org_id!r} not found")
        if any(
            w.org_id == workspace.org_id and w.slug == workspace.slug
            for w in self.workspaces.values()
        ):
            raise ConflictError(f"Workspace slug {workspace.slug!r} already exists")
        self.workspaces[workspace.workspace_id] = workspace
        return workspace

    async def list_workspaces(self, *, org_id: str) -> list[WorkspaceRecord]:
        return [w for w in self.workspaces.values() if w.org_id == org_id]

    async def count_org_workspaces(self, *, org_id: str) -> int:
        return sum(1 for w in self.workspaces.values() if w.org_id == org_id)

    async def create_site(self, *, site: SiteRecord) -> SiteRecord:
        ws = self.workspaces.get(site.workspace_id)
        if ws is None:
            raise NotFoundError(f"Workspace {site.workspace_id!r} not found")
        if ws.org_id != site.org_id:
            raise CrossTenantAccessError("Cross-tenant workspace FK rejected")
        self.sites[site.site_id] = site
        return site

    async def list_sites(
        self, *, org_id: str, workspace_id: str | None = None
    ) -> list[SiteRecord]:
        return [
            s
            for s in self.sites.values()
            if s.org_id == org_id and (workspace_id is None or s.workspace_id == workspace_id)
        ]

    async def create_team(self, *, team: TeamRecord) -> TeamRecord:
        if team.org_id not in self.orgs:
            raise NotFoundError(f"Organization {team.org_id!r} not found")
        self.teams[team.team_id] = team
        return team

    async def list_teams(self, *, org_id: str) -> list[TeamRecord]:
        return [t for t in self.teams.values() if t.org_id == org_id]

    async def add_org_member(self, *, member: OrgMembershipRecord) -> OrgMembershipRecord:
        if member.org_id not in self.orgs:
            raise NotFoundError(f"Organization {member.org_id!r} not found")
        key = (member.org_id, member.user_id)
        if key in self.org_members:
            raise ConflictError(f"Member {member.user_id!r} already belongs to org")
        self.org_members[key] = member
        return member

    async def list_org_members(self, *, org_id: str) -> list[OrgMembershipRecord]:
        return [m for (o, _), m in self.org_members.items() if o == org_id]

    async def update_org_member_role(
        self, *, org_id: str, user_id: str, new_role: OrgRole
    ) -> OrgMembershipRecord:
        owners = [
            m.user_id
            for (o, _), m in self.org_members.items()
            if o == org_id and m.role == OrgRole.OWNER and m.status == "active"
        ]
        ensure_last_owner_preserved(
            active_owner_ids=owners, target_user_id=user_id, new_role=new_role
        )
        key = (org_id, user_id)
        existing = self.org_members.get(key)
        if existing is None:
            raise NotFoundError(f"Member {user_id!r} not found")
        updated = existing.model_copy(update={"role": new_role})
        self.org_members[key] = updated
        return updated

    async def remove_org_member(self, *, org_id: str, user_id: str) -> None:
        owners = [
            m.user_id
            for (o, _), m in self.org_members.items()
            if o == org_id and m.role == OrgRole.OWNER and m.status == "active"
        ]
        ensure_last_owner_preserved(
            active_owner_ids=owners, target_user_id=user_id, new_role=None
        )
        if (org_id, user_id) not in self.org_members:
            raise NotFoundError(f"Member {user_id!r} not found")
        del self.org_members[(org_id, user_id)]

    async def add_team_member(
        self, *, membership: TeamMembershipRecord
    ) -> TeamMembershipRecord:
        team = self.teams.get(membership.team_id)
        if team is None or team.org_id != membership.org_id:
            raise CrossTenantAccessError("Team/Org lineage mismatch")
        self.team_members[(membership.team_id, membership.user_id)] = membership
        return membership

    async def create_agent_principal(
        self, *, agent: AgentPrincipalRecord
    ) -> AgentPrincipalRecord:
        if agent.org_id not in self.orgs:
            raise NotFoundError(f"Organization {agent.org_id!r} not found")
        self.agents[(agent.org_id, agent.agent_id)] = agent
        return agent

    async def get_agent_principal(
        self, *, org_id: str, agent_id: str
    ) -> AgentPrincipalRecord | None:
        return self.agents.get((org_id, agent_id))

    async def list_agents(self, *, org_id: str) -> list[AgentPrincipalRecord]:
        return [a for (oid, _), a in self.agents.items() if oid == org_id]

    async def revoke_agent_principal(
        self, *, org_id: str, agent_id: str
    ) -> AgentPrincipalRecord:
        existing = self.agents.get((org_id, agent_id))
        if existing is None:
            raise NotFoundError(f"Agent {agent_id!r} not found")
        revoked = existing.model_copy(update={"revoked": True})
        self.agents[(org_id, agent_id)] = revoked
        return revoked


class InMemoryAuditChainRepository:
    """Append-only in-memory AuditChainPort verifying per-org SHA-256 chains."""

    def __init__(self) -> None:
        self._chains: dict[str, list[PolicyDecisionLog]] = {}

    async def append_decision(self, *, entry: PolicyDecisionLog) -> PolicyDecisionLog:
        self._chains.setdefault(entry.org_id, []).append(entry)
        return entry

    async def get_latest_hash(self, *, org_id: str) -> str:
        chain = self._chains.get(org_id, [])
        return chain[-1].entry_sha256 if chain else "0" * 64

    async def list_decisions(
        self, *, org_id: str, limit: int = 100
    ) -> list[PolicyDecisionLog]:
        return list(self._chains.get(org_id, [])[-limit:])

    async def verify_org_chain(self, *, org_id: str) -> tuple[bool, int]:
        entries = self._chains.get(org_id, [])
        prev = "0" * 64
        for entry in entries:
            if not entry.verify_hash() or entry.prev_audit_sha256 != prev:
                return False, len(entries)
            prev = entry.entry_sha256
        return True, len(entries)
