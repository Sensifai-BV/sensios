"""Zone 2 Edge Gateway outbound-only pull-sync agent & lease-fenced supervisor."""

from __future__ import annotations

import ssl
from dataclasses import dataclass
from typing import Any

import httpx

from robotops_adapter_sdk import EnvelopeSafetyError, EnvelopeSafetyGuard, HttpAdapterClient
from robotops_contracts import (
    AdapterExecuteRequest,
    AdapterHealthResponse,
    AdapterStepStatusResponse,
    MissionState,
    OperationalEnvelope,
)
from robotops_edge.wal_store import EdgeWALStore, StaleFencingTokenError


@dataclass(frozen=True)
class LocalAdapterTarget:
    robot_id: str
    adapter_base_url: str
    envelope: OperationalEnvelope


class EdgeGatewayAgent:
    """Outbound-only Edge Gateway holding ZERO inbound TCP ports."""

    def __init__(
        self,
        *,
        gateway_id: str,
        org_id: str,
        site_id: str,
        upstream_url: str,
        wal: EdgeWALStore,
        targets: dict[str, LocalAdapterTarget],
        ssl_context: ssl.SSLContext | bool = True,
        http_timeout_s: float = 5.0,
    ) -> None:
        self.gateway_id = gateway_id
        self.org_id = org_id
        self.site_id = site_id
        self.upstream_url = upstream_url.rstrip("/")
        self.wal = wal
        self.targets = targets
        self._ssl = ssl_context
        self._timeout_s = http_timeout_s

    def _adapter_for(self, robot_id: str) -> tuple[LocalAdapterTarget, HttpAdapterClient]:
        target = self.targets.get(robot_id)
        if target is None:
            raise KeyError(f"Unknown local robot target {robot_id!r}")
        return target, HttpAdapterClient(
            base_url=target.adapter_base_url, robot_id=robot_id
        )

    async def probe_local_health(self) -> dict[str, AdapterHealthResponse]:
        snapshots: dict[str, AdapterHealthResponse] = {}
        for robot_id, target in self.targets.items():
            client = HttpAdapterClient(base_url=target.adapter_base_url, robot_id=robot_id)
            try:
                health = await client.health_probe()
            except Exception as exc:
                self.wal.record_fault(
                    org_id=self.org_id,
                    robot_id=robot_id,
                    severity="warn",
                    message=f"Local adapter health probe failed: {exc}",
                )
                continue
            snapshots[robot_id] = health
            self.wal.enqueue_outbox(
                org_id=self.org_id,
                site_id=self.site_id,
                robot_id=robot_id,
                kind="robot.health",
                payload=health.model_dump(mode="json"),
                idempotency_key=(
                    f"hlth:{robot_id}:{health.active_correlation_id or 'idle'}:"
                    f"{int(health.ros_ok)}:{health.freshness_ms // 1000}"
                ),
            )
        return snapshots

    async def execute_local_step(
        self, request: AdapterExecuteRequest
    ) -> AdapterStepStatusResponse:
        env = request.envelope
        if env.org_id != self.org_id or env.site_id != self.site_id:
            raise StaleFencingTokenError("Cross-tenant or cross-site envelope rejected at edge")

        cached = self.wal.get_execution(env.step_correlation_id)
        if cached is not None:
            return AdapterStepStatusResponse.model_validate(cached)

        try:
            self.wal.claim_or_advance_lease(
                robot_id=env.robot_id,
                org_id=self.org_id,
                fencing_token=env.fencing_token,
                holder=f"mission:{env.mission_id}",
            )
        except StaleFencingTokenError as exc:
            self.wal.record_fault(
                org_id=self.org_id,
                robot_id=env.robot_id,
                severity="error",
                message=str(exc),
                context={"correlation_id": env.step_correlation_id},
            )
            raise

        target, client = self._adapter_for(env.robot_id)
        try:
            health = await client.health_probe()
            EnvelopeSafetyGuard.validate_dispatch(
                request=request, envelope=target.envelope, health=health
            )
        except (EnvelopeSafetyError, httpx.HTTPError) as exc:
            self.wal.record_fault(
                org_id=self.org_id,
                robot_id=env.robot_id,
                severity="error",
                message=f"Edge safety gate blocked dispatch: {exc}",
                context={"correlation_id": env.step_correlation_id},
            )
            failed = AdapterStepStatusResponse(
                step_correlation_id=env.step_correlation_id,
                state=MissionState.FAILED,
                message=str(exc),
                postcondition_met=False,
                evidence={"blocked_at": "edge_gateway"},
            )
            self.wal.record_execution(
                step_correlation_id=env.step_correlation_id,
                mission_id=env.mission_id,
                robot_id=env.robot_id,
                fencing_token=env.fencing_token,
                state=failed.state.value,
                result=failed.model_dump(mode="json"),
            )
            return failed

        try:
            status = await client.execute_step(request)
        except httpx.HTTPError as exc:
            is_conflict = (
                isinstance(exc, httpx.HTTPStatusError)
                and 400 <= exc.response.status_code < 500
            )
            status = AdapterStepStatusResponse(
                step_correlation_id=env.step_correlation_id,
                state=MissionState.FAILED if is_conflict else MissionState.OUTCOME_UNKNOWN,
                message=f"Adapter step execution error: {exc}",
                postcondition_met=False if is_conflict else None,
            )
        self.wal.record_execution(
            step_correlation_id=env.step_correlation_id,
            mission_id=env.mission_id,
            robot_id=env.robot_id,
            fencing_token=env.fencing_token,
            state=status.state.value,
            result=status.model_dump(mode="json"),
        )
        self.wal.enqueue_outbox(
            org_id=self.org_id,
            site_id=self.site_id,
            robot_id=env.robot_id,
            kind="step.status",
            payload=status.model_dump(mode="json"),
            idempotency_key=f"step:{env.step_correlation_id}:{status.state.value}",
        )
        return status

    async def sync_once(self) -> dict[str, Any]:
        """Single outbound-only mTLS sync pass flushing WAL outbox and pulling commands."""
        pending = self.wal.pending_outbox(limit=100)
        body = {
            "gateway_id": self.gateway_id,
            "org_id": self.org_id,
            "site_id": self.site_id,
            "events": [
                {
                    "seq": e.seq,
                    "event_id": e.event_id,
                    "robot_id": e.robot_id,
                    "kind": e.kind,
                    "payload": e.payload,
                    "idempotency_key": e.idempotency_key,
                    "created_at": e.created_at,
                }
                for e in pending
            ],
        }
        try:
            async with httpx.AsyncClient(
                trust_env=False,
                verify=self._ssl,
                timeout=self._timeout_s,
            ) as client:
                resp = await client.post(
                    f"{self.upstream_url}/v1/edge/sync",
                    json=body,
                )
                resp.raise_for_status()
                reply = dict(resp.json())
        except (httpx.HTTPError, ssl.SSLError, OSError) as exc:
            return {"online": False, "acked": 0, "dispatched": 0, "error": str(exc)}

        acked_seqs = [int(s) for s in reply.get("acked_seqs", [])]
        acked_count = self.wal.mark_acked(acked_seqs)

        dispatched = 0
        for raw_cmd in reply.get("commands", []):
            if isinstance(raw_cmd, dict) and raw_cmd.get("command_kind") == "cancel":
                env_data = dict(raw_cmd.get("envelope", {}))
                robot_id = str(raw_cmd.get("robot_id", ""))
                corr = str(env_data.get("step_correlation_id", ""))
                reason = str(env_data.get("reason", "Cancelled by control plane"))
                if robot_id in self.targets and corr:
                    _, cli = self._adapter_for(robot_id)
                    cxl = await cli.cancel_step(corr, reason)
                    self.wal.enqueue_outbox(
                        org_id=self.org_id,
                        site_id=self.site_id,
                        robot_id=robot_id,
                        kind="step.status",
                        payload={
                            "step_correlation_id": corr,
                            "state": cxl.terminal_state.value,
                            "message": cxl.message,
                            "postcondition_met": False,
                        },
                        idempotency_key=f"step-cxl:{corr}:{cxl.terminal_state.value}",
                    )
                    dispatched += 1
                continue
            cmd_payload = (
                {"envelope": raw_cmd["envelope"]}
                if isinstance(raw_cmd, dict) and "envelope" in raw_cmd
                else raw_cmd
            )
            req = AdapterExecuteRequest.model_validate(cmd_payload)
            await self.execute_local_step(req)
            dispatched += 1

        return {"online": True, "acked": acked_count, "dispatched": dispatched}
