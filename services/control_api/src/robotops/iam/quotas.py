"""Edition-aware quota gate guaranteeing safety/security actions are NEVER gated."""

from __future__ import annotations

from typing import Literal

from robotops.config import RobotOpsSettings
from robotops.domain.errors import QuotaExceededError

SAFETY_EXEMPT_ACTIONS: frozenset[str] = frozenset(
    {
        "robot.estop",
        "mission.cancel",
        "mission.reconcile",
        "health.probe",
        "audit.read",
        "telemetry.safety_read",
        "auth.login",
    }
)


class CommunityQuotaEvaluator:
    """Configurable Community quota evaluator that never throttles safety operations."""

    def __init__(self, settings: RobotOpsSettings) -> None:
        self._settings = settings

    def is_safety_exempt_action(self, action: str) -> bool:
        return action in SAFETY_EXEMPT_ACTIONS

    async def assert_quota_allows(
        self,
        *,
        org_id: str,
        resource: Literal["orgs", "workspaces", "robots", "users", "retention_days"],
        current_count: int,
        action: str = "admin.create",
    ) -> None:
        if self.is_safety_exempt_action(action):
            return
        if self._settings.edition == "enterprise":
            return

        limits: dict[str, int] = {
            "orgs": self._settings.community_max_orgs,
            "workspaces": self._settings.community_max_workspaces_per_org,
            "robots": self._settings.community_max_robots_per_org,
            "users": self._settings.community_max_users_per_org,
            "retention_days": 30,
        }
        limit = limits[resource]
        if current_count >= limit:
            raise QuotaExceededError(
                f"Community quota reached for org={org_id!r} resource={resource} "
                f"({current_count}/{limit})"
            )
