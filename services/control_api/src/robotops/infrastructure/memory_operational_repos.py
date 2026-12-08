"""In-memory operational stores matching PG 17 stores 1:1 for isolated unit tests/dev."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from robotops.domain.errors import ConflictError, NotFoundError
from robotops.ports.interfaces import PersistedMission
from robotops_contracts import (
    AdapterHealthResponse,
    CanonicalRobot,
    MissionSpec,
)


class InMemoryRobotRegistryStore:
    """In-memory RobotRegistryStorePort implementation."""

    def __init__(self) -> None:
        self._robots: dict[str, CanonicalRobot] = {}
        self._adapter_urls: dict[str, str] = {}
        self._health: dict[str, AdapterHealthResponse] = {}
        self._fencing_tokens: dict[str, int] = {}
        self._active_leases: dict[str, str] = {}
        self._gateways: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def upsert_robot(
        self, *, robot: CanonicalRobot, adapter_url: str | None = None
    ) -> CanonicalRobot:
        self._robots[robot.robot_id] = robot
        self._fencing_tokens.setdefault(robot.robot_id, 0)
        if adapter_url is not None:
            self._adapter_urls[robot.robot_id] = adapter_url.rstrip("/")
        return robot

    async def get_robot(self, *, org_id: str, robot_id: str) -> CanonicalRobot | None:
        robot = self._robots.get(robot_id)
        if robot is None or robot.org_id != org_id:
            return None
        return robot

    async def list_robots(
        self, *, org_id: str, workspace_id: str | None = None, site_id: str | None = None
    ) -> list[CanonicalRobot]:
        return [
            r
            for r in self._robots.values()
            if r.org_id == org_id
            and (workspace_id is None or r.workspace_id == workspace_id)
            and (site_id is None or r.site_id == site_id)
        ]

    async def get_adapter_url(self, *, org_id: str, robot_id: str) -> str | None:
        robot = await self.get_robot(org_id=org_id, robot_id=robot_id)
        if robot is None:
            return None
        return self._adapter_urls.get(robot_id)

    async def set_adapter_url(
        self, *, org_id: str, robot_id: str, adapter_url: str
    ) -> None:
        robot = await self.get_robot(org_id=org_id, robot_id=robot_id)
        if robot is None:
            raise NotFoundError(f"Robot {robot_id!r} not found")
        self._adapter_urls[robot_id] = adapter_url.rstrip("/")

    async def save_health(
        self,
        *,
        org_id: str,
        robot_id: str,
        health: AdapterHealthResponse,
        updated_robot: CanonicalRobot,
    ) -> CanonicalRobot:
        if robot_id not in self._robots or self._robots[robot_id].org_id != org_id:
            raise NotFoundError(f"Robot {robot_id!r} not found")
        self._health[robot_id] = health
        self._robots[robot_id] = updated_robot
        return updated_robot

    async def get_health(
        self, *, org_id: str, robot_id: str
    ) -> AdapterHealthResponse | None:
        robot = await self.get_robot(org_id=org_id, robot_id=robot_id)
        if robot is None:
            return None
        return self._health.get(robot_id)

    async def acquire_lease(
        self, *, org_id: str, robot_id: str, holder_mission_id: str
    ) -> int:
        async with self._lock:
            robot = self._robots.get(robot_id)
            if robot is None or robot.org_id != org_id:
                raise NotFoundError(f"Robot {robot_id!r} not found")
            current_holder = self._active_leases.get(robot_id)
            if current_holder is not None and current_holder != holder_mission_id:
                raise ConflictError(
                    f"Robot {robot_id} busy with active mission {current_holder!r}"
                )
            token = self._fencing_tokens.get(robot_id, 0) + 1
            self._fencing_tokens[robot_id] = token
            self._active_leases[robot_id] = holder_mission_id
            return token

    async def advance_fencing_token(self, *, org_id: str, robot_id: str) -> int:
        async with self._lock:
            robot = self._robots.get(robot_id)
            if robot is None or robot.org_id != org_id:
                raise NotFoundError(f"Robot {robot_id!r} not found")
            token = self._fencing_tokens.get(robot_id, 0) + 1
            self._fencing_tokens[robot_id] = token
            self._active_leases.pop(robot_id, None)
            return token

    async def release_lease(
        self, *, org_id: str, robot_id: str, holder_mission_id: str
    ) -> None:
        async with self._lock:
            robot = self._robots.get(robot_id)
            if robot is None or robot.org_id != org_id:
                raise NotFoundError(f"Robot {robot_id!r} not found")
            if self._active_leases.get(robot_id) == holder_mission_id:
                self._active_leases.pop(robot_id, None)

    async def get_fencing_token(self, *, org_id: str, robot_id: str) -> int:
        robot = await self.get_robot(org_id=org_id, robot_id=robot_id)
        if robot is None:
            return 0
        return self._fencing_tokens.get(robot_id, 0)

    async def get_active_lease_holder(
        self, *, org_id: str, robot_id: str
    ) -> str | None:
        robot = await self.get_robot(org_id=org_id, robot_id=robot_id)
        if robot is None:
            return None
        return self._active_leases.get(robot_id)

    async def record_gateway_sync(
        self,
        *,
        org_id: str,
        site_id: str,
        gateway_id: str,
        spiffe_uri: str,
        events_count: int,
    ) -> dict[str, Any]:
        rec = {
            "gateway_id": gateway_id,
            "org_id": org_id,
            "site_id": site_id,
            "spiffe_uri": spiffe_uri,
            "status": "online",
            "last_sync_at": datetime.now(UTC).isoformat(),
            "last_events_count": events_count,
        }
        self._gateways[gateway_id] = rec
        return rec

    async def list_gateways(self, *, org_id: str) -> list[dict[str, Any]]:
        return [g for g in self._gateways.values() if g["org_id"] == org_id]


class InMemoryMissionOpsStore:
    """In-memory MissionOpsStorePort matching PG 17 mission, edge & telemetry stores."""

    def __init__(self) -> None:
        self._missions: dict[str, PersistedMission] = {}
        self._idem: dict[tuple[str, str], str] = {}
        self._consumed_nonces: set[tuple[str, str]] = set()
        self._edge_cmds: list[dict[str, Any]] = []
        self._edge_events: set[tuple[str, str]] = set()
        self._telemetry: list[dict[str, Any]] = []
        self._sim_runs: list[dict[str, Any]] = []
        self._lock = asyncio.Lock()

    def _clone(self, m: PersistedMission) -> PersistedMission:
        return PersistedMission(
            spec=MissionSpec.model_validate(m.spec.model_dump(mode="json")),
            spec_hash=m.spec_hash,
            risk_class=m.risk_class,
            created_by=m.created_by,
            state=m.state,
            approval=m.approval.model_copy() if m.approval else None,
            fencing_token=m.fencing_token,
            step_correlation_id=m.step_correlation_id,
            evidence=m.evidence.model_copy() if m.evidence else None,
            audit_hash_tail=m.audit_hash_tail,
            reconciliation_required=m.reconciliation_required,
            updated_at=m.updated_at,
        )

    async def create_mission(
        self, *, mission: PersistedMission
    ) -> tuple[PersistedMission, bool]:
        async with self._lock:
            ikey = (mission.spec.org_id, mission.spec.idempotency_key)
            existing_id = self._idem.get(ikey)
            if existing_id is not None:
                existing = self._missions[existing_id]
                if existing.spec_hash != mission.spec_hash:
                    raise ConflictError(
                        "idempotency_key reused with conflicting MissionSpec payload"
                    )
                return self._clone(existing), False
            if mission.spec.mission_id in self._missions:
                raise ConflictError(f"Duplicate mission_id {mission.spec.mission_id!r}")
            stored = self._clone(mission)
            self._missions[stored.spec.mission_id] = stored
            self._idem[ikey] = stored.spec.mission_id
            return self._clone(stored), True

    async def get_mission(
        self, *, org_id: str, mission_id: str
    ) -> PersistedMission | None:
        m = self._missions.get(mission_id)
        if m is None or m.spec.org_id != org_id:
            return None
        return self._clone(m)

    async def find_mission_by_correlation(
        self, *, org_id: str, step_correlation_id: str
    ) -> PersistedMission | None:
        for m in self._missions.values():
            if m.spec.org_id == org_id and m.step_correlation_id == step_correlation_id:
                return self._clone(m)
        return None

    async def list_missions(
        self,
        *,
        org_id: str,
        workspace_id: str | None = None,
        site_id: str | None = None,
    ) -> list[PersistedMission]:
        return [
            self._clone(m)
            for m in self._missions.values()
            if m.spec.org_id == org_id
            and (workspace_id is None or m.spec.workspace_id == workspace_id)
            and (site_id is None or m.spec.site_id == site_id)
        ]

    async def save_mission(self, *, mission: PersistedMission) -> PersistedMission:
        async with self._lock:
            stored = self._clone(mission)
            self._missions[stored.spec.mission_id] = stored
            return self._clone(stored)

    async def is_nonce_consumed(self, *, org_id: str, nonce: str) -> bool:
        return (org_id, nonce) in self._consumed_nonces

    async def consume_approval_nonce(
        self, *, org_id: str, approval_id: str, nonce: str
    ) -> None:
        async with self._lock:
            if (org_id, nonce) in self._consumed_nonces:
                raise ConflictError("Approval nonce already decided or consumed")
            self._consumed_nonces.add((org_id, nonce))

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
    ) -> str:
        cmd_id = f"ecmd-{uuid.uuid4().hex[:12]}"
        self._edge_cmds.append(
            {
                "command_id": cmd_id,
                "org_id": org_id,
                "gateway_id": gateway_id,
                "robot_id": robot_id,
                "mission_id": mission_id,
                "step_correlation_id": step_correlation_id,
                "fencing_token": fencing_token,
                "command_kind": command_kind,
                "envelope": envelope,
                "status": "queued",
                "result_json": None,
            }
        )
        return cmd_id

    async def claim_pending_edge_commands(
        self, *, org_id: str, gateway_id: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        claimed: list[dict[str, Any]] = []
        for cmd in self._edge_cmds:
            if (
                cmd["org_id"] == org_id
                and cmd["gateway_id"] == gateway_id
                and cmd["status"] == "queued"
            ):
                cmd["status"] = "dispatched"
                claimed.append(
                    {
                        "command_id": cmd["command_id"],
                        "command_kind": cmd["command_kind"],
                        "robot_id": cmd["robot_id"],
                        "mission_id": cmd["mission_id"],
                        "step_correlation_id": cmd["step_correlation_id"],
                        "envelope": cmd["envelope"],
                    }
                )
                if len(claimed) >= limit:
                    break
        return claimed

    async def complete_edge_command(
        self,
        *,
        org_id: str,
        step_correlation_id: str,
        status: str,
        result_json: dict[str, Any],
    ) -> None:
        for cmd in self._edge_cmds:
            if cmd["org_id"] == org_id and cmd["step_correlation_id"] == step_correlation_id:
                cmd["status"] = status
                cmd["result_json"] = result_json

    async def record_edge_event_if_new(
        self,
        *,
        org_id: str,
        gateway_id: str,
        robot_id: str,
        kind: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> bool:
        key = (org_id, idempotency_key)
        if key in self._edge_events:
            return False
        self._edge_events.add(key)
        return True

    async def record_telemetry_artifact(
        self, *, org_id: str, artifact: dict[str, Any]
    ) -> dict[str, Any]:
        art_id = str(artifact.get("artifact_id") or f"tel-{uuid.uuid4().hex[:12]}")
        rec = {
            **artifact,
            "artifact_id": art_id,
            "org_id": org_id,
            "created_at": artifact.get("created_at") or datetime.now(UTC).isoformat(),
        }
        self._telemetry.append(rec)
        return rec

    async def list_telemetry_artifacts(
        self, *, org_id: str, robot_id: str | None = None, mission_id: str | None = None
    ) -> list[dict[str, Any]]:
        return [
            t
            for t in reversed(self._telemetry)
            if t["org_id"] == org_id
            and (robot_id is None or t["robot_id"] == robot_id)
            and (mission_id is None or t.get("mission_id") == mission_id)
        ]

    async def record_sim_run(
        self, *, org_id: str, run: dict[str, Any]
    ) -> dict[str, Any]:
        run_id = str(run.get("run_id") or f"sim-{uuid.uuid4().hex[:10]}")
        rec = {
            **run,
            "run_id": run_id,
            "org_id": org_id,
            "created_at": run.get("created_at") or datetime.now(UTC).isoformat(),
        }
        self._sim_runs.append(rec)
        return rec

    async def list_sim_runs(self, *, org_id: str) -> list[dict[str, Any]]:
        return [r for r in reversed(self._sim_runs) if r["org_id"] == org_id]


class InMemoryEnterpriseOpsStore:
    """In-memory Enterprise billing/license metadata store for dev sandbox mode."""

    def __init__(self) -> None:
        self._billing: dict[str, Literal["active", "grace", "readonly_non_safety"]] = {}
        self._licenses: dict[str, dict[str, Any]] = {}

    async def set_billing_state(
        self, *, org_id: str, state: Literal["active", "grace", "readonly_non_safety"]
    ) -> None:
        self._billing[org_id] = state

    async def get_billing_state(
        self, *, org_id: str
    ) -> Literal["active", "grace", "readonly_non_safety"]:
        return self._billing.get(org_id, "active")

    async def save_offline_license(
        self,
        *,
        org_id: str,
        license_id: str,
        installation_id: str,
        expires_at: datetime,
        features: list[str],
        raw_jws: str,
    ) -> dict[str, Any]:
        rec = {
            "license_id": license_id,
            "org_id": org_id,
            "installation_id": installation_id,
            "expires_at": expires_at.isoformat(),
            "features": features,
            "raw_jws": raw_jws,
            "installed_at": datetime.now(UTC).isoformat(),
        }
        self._licenses[org_id] = rec
        return rec

    async def get_offline_license(self, *, org_id: str) -> dict[str, Any] | None:
        return self._licenses.get(org_id)
