"""RBAC + ABAC + AI Agent effective permission intersection & Last-Owner protection."""

from __future__ import annotations

from robotops.domain.errors import (
    CrossTenantAccessError,
    LastOwnerProtectionError,
    PermissionDeniedError,
)
from robotops.domain.models import (
    AuthenticatedPrincipal,
    OrgRole,
    Permission,
    PrincipalKind,
)
from robotops_contracts import RiskClass

ROLE_PERMISSIONS: dict[OrgRole, frozenset[Permission]] = {
    OrgRole.OWNER: frozenset(Permission),
    OrgRole.ADMIN: frozenset(
        {
            Permission.ORG_MANAGE,
            Permission.TEAM_MANAGE,
            Permission.SITE_READ,
            Permission.SITE_WRITE,
            Permission.ROBOT_READ,
            Permission.ROBOT_DISPATCH,
            Permission.ROBOT_ESTOP,
            Permission.MISSION_CREATE,
            Permission.MISSION_APPROVE,
            Permission.MISSION_CANCEL,
            Permission.MISSION_RECONCILE,
            Permission.AUDIT_READ,
            Permission.BILLING_MANAGE,
            Permission.DEPLOYMENT_MANAGE,
            Permission.SIM_RUN,
            Permission.TELEMETRY_READ,
        }
    ),
    OrgRole.OPERATOR: frozenset(
        {
            Permission.SITE_READ,
            Permission.ROBOT_READ,
            Permission.ROBOT_DISPATCH,
            Permission.ROBOT_ESTOP,
            Permission.MISSION_CREATE,
            Permission.MISSION_CANCEL,
            Permission.MISSION_RECONCILE,
            Permission.SIM_RUN,
            Permission.TELEMETRY_READ,
        }
    ),
    OrgRole.REVIEWER: frozenset(
        {
            Permission.SITE_READ,
            Permission.ROBOT_READ,
            Permission.ROBOT_ESTOP,
            Permission.MISSION_APPROVE,
            Permission.MISSION_CANCEL,
            Permission.MISSION_RECONCILE,
            Permission.AUDIT_READ,
            Permission.TELEMETRY_READ,
        }
    ),
    OrgRole.AUDITOR: frozenset(
        {
            Permission.SITE_READ,
            Permission.ROBOT_READ,
            Permission.AUDIT_READ,
            Permission.TELEMETRY_READ,
        }
    ),
    OrgRole.VIEWER: frozenset(
        {
            Permission.SITE_READ,
            Permission.ROBOT_READ,
            Permission.TELEMETRY_READ,
        }
    ),
}

_AGENT_DISALLOWED_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.ORG_MANAGE,
        Permission.TEAM_MANAGE,
        Permission.BILLING_MANAGE,
        Permission.DEPLOYMENT_MANAGE,
        Permission.MISSION_APPROVE,
    }
)

_RISK_ORDER: dict[RiskClass, int] = {
    RiskClass.READ: 0,
    RiskClass.LOW_MOTION: 1,
    RiskClass.HIGH_RISK_ACTUATION: 2,
    RiskClass.DESTRUCTIVE: 3,
}


def evaluate_effective_permissions(
    principal: AuthenticatedPrincipal,
    *,
    target_org_id: str,
    target_workspace_id: str | None = None,
    target_site_id: str | None = None,
    capability_id: str | None = None,
    risk_class: RiskClass | None = None,
) -> frozenset[Permission]:
    """Compute effective permissions from RBAC role, tenant ABAC scope, and agent ceiling."""
    if principal.org_id != target_org_id:
        raise CrossTenantAccessError(
            f"Principal org {principal.org_id!r} cannot access target org {target_org_id!r}"
        )

    effective = ROLE_PERMISSIONS[principal.role]
    if principal.delegated_role is not None:
        effective = effective & ROLE_PERMISSIONS[principal.delegated_role]

    if principal.allowed_workspace_ids and target_workspace_id is not None:
        if target_workspace_id not in principal.allowed_workspace_ids:
            raise PermissionDeniedError(
                f"Principal is outside allowed workspaces for {target_workspace_id!r}"
            )

    if principal.allowed_site_ids and target_site_id is not None:
        if target_site_id not in principal.allowed_site_ids:
            raise PermissionDeniedError(
                f"Principal is outside allowed sites for {target_site_id!r}"
            )

    if principal.kind == PrincipalKind.AI_AGENT:
        if not principal.delegated_user_id or not principal.agent_id:
            raise PermissionDeniedError("AI agent token requires delegated_user_id and agent_id")
        effective = effective - _AGENT_DISALLOWED_PERMISSIONS
        if risk_class is not None:
            if _RISK_ORDER[risk_class] > _RISK_ORDER[principal.max_risk_class]:
                raise PermissionDeniedError(
                    f"Risk class {risk_class.value} exceeds agent ceiling "
                    f"{principal.max_risk_class.value}"
                )
        if capability_id is not None:
            if not principal.allowed_capabilities:
                raise PermissionDeniedError(
                    "AI agent lacks explicit capability_scope allowlist"
                )
            if capability_id not in principal.allowed_capabilities:
                raise PermissionDeniedError(
                    f"Capability {capability_id!r} not in AI agent allowlist"
                )

    return effective


def require_permission(
    principal: AuthenticatedPrincipal,
    *,
    permission: Permission,
    target_org_id: str,
    target_workspace_id: str | None = None,
    target_site_id: str | None = None,
    capability_id: str | None = None,
    risk_class: RiskClass | None = None,
) -> None:
    """Assert that principal retains `permission` after RBAC+ABAC+Agent intersection."""
    effective = evaluate_effective_permissions(
        principal,
        target_org_id=target_org_id,
        target_workspace_id=target_workspace_id,
        target_site_id=target_site_id,
        capability_id=capability_id,
        risk_class=risk_class,
    )
    if permission not in effective:
        raise PermissionDeniedError(
            f"Missing permission {permission.value} for principal {principal.sub!r}"
        )


def ensure_last_owner_preserved(
    *,
    active_owner_ids: list[str],
    target_user_id: str,
    new_role: OrgRole | None,
) -> None:
    """Domain Last-Owner guard guaranteeing HTTP 409 parity with PostgreSQL trigger."""
    if target_user_id in active_owner_ids and new_role != OrgRole.OWNER:
        if len(active_owner_ids) <= 1:
            raise LastOwnerProtectionError(
                "Cannot remove or demote the final active owner of the organization"
            )
