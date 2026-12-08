"""Tenant-scoped Robot, Capability, Lease Fencing & Edge Gateway Registry."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from robotops.domain.errors import NotFoundError
from robotops.iam.isolation import assert_api_org_match
from robotops.infrastructure.memory_operational_repos import InMemoryRobotRegistryStore
from robotops.ports.interfaces import RobotRegistryStorePort
from robotops_contracts import (
    AdapterHealthResponse,
    CanonicalRobot,
    CapabilityStatus,
    ConnectionState,
    compute_truthful_capability_status,
)


class RobotRegistryService:
    """Authoritative robot & gateway lease registry backed by RobotRegistryStorePort."""

    def __init__(self, store: RobotRegistryStorePort | None = None) -> None:
        self._store: RobotRegistryStorePort = store or InMemoryRobotRegistryStore()

    async def register_robot(
        self, robot: CanonicalRobot, *, adapter_url: str | None = None
    ) -> CanonicalRobot:
        return await self._store.upsert_robot(robot=robot, adapter_url=adapter_url)

    async def get_robot(self, *, org_id: str, robot_id: str) -> CanonicalRobot:
        robot = await self._store.get_robot(org_id=org_id, robot_id=robot_id)
        if robot is None:
            raise NotFoundError(f"Robot {robot_id!r} not found")
        assert_api_org_match(org_id, robot.org_id)
        return robot

    async def list_robots(
        self,
        *,
        org_id: str,
        workspace_id: str | None = None,
        site_id: str | None = None,
    ) -> list[CanonicalRobot]:
        return await self._store.list_robots(
            org_id=org_id, workspace_id=workspace_id, site_id=site_id
        )

    async def get_adapter_url(self, *, org_id: str, robot_id: str) -> str | None:
        return await self._store.get_adapter_url(org_id=org_id, robot_id=robot_id)

    async def set_adapter_url(
        self, *, org_id: str, robot_id: str, adapter_url: str
    ) -> None:
        await self._store.set_adapter_url(
            org_id=org_id, robot_id=robot_id, adapter_url=adapter_url
        )

    async def update_live_health(
        self, *, org_id: str, robot_id: str, health: AdapterHealthResponse
    ) -> CanonicalRobot:
        robot = await self.get_robot(org_id=org_id, robot_id=robot_id)
        cap_state = compute_truthful_capability_status(
            topic_or_endpoint_present=health.ros_ok,
            active_health_ping_ok=health.active_health_ping_ok,
            freshness_ms=health.freshness_ms,
            max_stale_ms=2000,
        )
        conn = (
            ConnectionState.ONLINE
            if cap_state == CapabilityStatus.AVAILABLE
            else ConnectionState.DEGRADED
            if health.ros_ok
            else ConnectionState.OFFLINE
        )
        updated_caps = [c.model_copy(update={"status": cap_state}) for c in robot.capabilities]
        updated = robot.model_copy(
            update={
                "connection_state": conn,
                "telemetry_freshness_ms": health.freshness_ms,
                "active_health_ping_ok": health.active_health_ping_ok,
                "estop_asserted": health.estop_asserted,
                "capabilities": updated_caps,
                "provenance_timestamp": datetime.now(UTC),
            }
        )
        return await self._store.save_health(
            org_id=org_id, robot_id=robot_id, health=health, updated_robot=updated
        )

    async def get_live_health(
        self, *, org_id: str, robot_id: str
    ) -> AdapterHealthResponse | None:
        await self.get_robot(org_id=org_id, robot_id=robot_id)
        return await self._store.get_health(org_id=org_id, robot_id=robot_id)

    async def trigger_estop(self, *, org_id: str, robot_id: str) -> CanonicalRobot:
        robot = await self.get_robot(org_id=org_id, robot_id=robot_id)
        health = await self._store.get_health(org_id=org_id, robot_id=robot_id)
        if health is None:
            health = AdapterHealthResponse(
                adapter_id=robot.adapter_id,
                adapter_version=robot.adapter_version,
                middleware=robot.middleware,
                ros_ok=True,
                active_health_ping_ok=robot.active_health_ping_ok,
                freshness_ms=robot.telemetry_freshness_ms,
                estop_asserted="true",
            )
        else:
            health = health.model_copy(update={"estop_asserted": "true"})
        updated = robot.model_copy(
            update={
                "estop_asserted": "true",
                "provenance_timestamp": datetime.now(UTC),
            }
        )
        return await self._store.save_health(
            org_id=org_id, robot_id=robot_id, health=health, updated_robot=updated
        )

    async def clear_estop(self, *, org_id: str, robot_id: str) -> CanonicalRobot:
        robot = await self.get_robot(org_id=org_id, robot_id=robot_id)
        health = await self._store.get_health(org_id=org_id, robot_id=robot_id)
        if health is None:
            health = AdapterHealthResponse(
                adapter_id=robot.adapter_id,
                adapter_version=robot.adapter_version,
                middleware=robot.middleware,
                ros_ok=True,
                active_health_ping_ok=robot.active_health_ping_ok,
                freshness_ms=robot.telemetry_freshness_ms,
                estop_asserted="false",
            )
        else:
            health = health.model_copy(update={"estop_asserted": "false"})
        updated = robot.model_copy(
            update={
                "estop_asserted": "false",
                "provenance_timestamp": datetime.now(UTC),
            }
        )
        return await self._store.save_health(
            org_id=org_id, robot_id=robot_id, health=health, updated_robot=updated
        )

    async def acquire_robot_lease(
        self, *, org_id: str, robot_id: str, holder_mission_id: str
    ) -> int:
        return await self._store.acquire_lease(
            org_id=org_id, robot_id=robot_id, holder_mission_id=holder_mission_id
        )

    async def advance_fencing_token(self, *, org_id: str, robot_id: str) -> int:
        return await self._store.advance_fencing_token(org_id=org_id, robot_id=robot_id)

    async def release_robot_lease(
        self, *, org_id: str, robot_id: str, holder_mission_id: str
    ) -> None:
        await self._store.release_lease(
            org_id=org_id, robot_id=robot_id, holder_mission_id=holder_mission_id
        )

    async def current_fencing_token(self, robot_id: str, *, org_id: str) -> int:
        return await self._store.get_fencing_token(org_id=org_id, robot_id=robot_id)

    async def get_active_lease_holder(
        self, *, org_id: str, robot_id: str
    ) -> str | None:
        return await self._store.get_active_lease_holder(
            org_id=org_id, robot_id=robot_id
        )

    async def record_gateway_sync(
        self,
        *,
        org_id: str,
        site_id: str,
        gateway_id: str,
        spiffe_uri: str,
        events_count: int,
    ) -> dict[str, Any]:
        return await self._store.record_gateway_sync(
            org_id=org_id,
            site_id=site_id,
            gateway_id=gateway_id,
            spiffe_uri=spiffe_uri,
            events_count=events_count,
        )

    async def list_gateways(self, *, org_id: str) -> list[dict[str, Any]]:
        return await self._store.list_gateways(org_id=org_id)
