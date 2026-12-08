"""Ephemeral Playwright E2E helper for Community adapter simulation and Edge WAL recovery."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from robotops_contracts import (
    AdapterCancelResponse,
    AdapterExecuteRequest,
    AdapterHealthResponse,
    AdapterStepStatusResponse,
    MiddlewareKind,
    MissionState,
    OperationalEnvelope,
)
from robotops_edge import EdgeGatewayAgent, EdgeWALStore, LocalAdapterTarget


class EdgeTriggerBody(BaseModel):
    upstream_url: str
    adapter_url: str
    robot_id: str
    gateway_id: str
    phase: str = "all"


async def _run_edge_cycle(
    *,
    upstream_url: str,
    adapter_url: str,
    robot_id: str,
    gateway_id: str,
    phase: str,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="robotops-pw-edge-") as td:
        wal_path = Path(td) / "edge-wal.db"
        wal1 = EdgeWALStore(wal_path)
        targets = {
            robot_id: LocalAdapterTarget(
                robot_id=robot_id,
                adapter_base_url=adapter_url,
                envelope=OperationalEnvelope(max_linear_mps=1.5, max_angular_rps=2.0),
            )
        }
        agent1 = EdgeGatewayAgent(
            gateway_id=gateway_id,
            org_id="org-alpha",
            site_id="site-munich-1",
            upstream_url=upstream_url,
            wal=wal1,
            targets=targets,
        )
        await agent1.probe_local_health()
        s1 = await agent1.sync_once()
        if phase == "health":
            wal1.close()
            return {"sync1": s1}

        agent1.upstream_url = "http://127.0.0.1:29998/api"
        s_drop = await agent1.sync_once()
        wal1.close()

        wal2 = EdgeWALStore(wal_path)
        agent2 = EdgeGatewayAgent(
            gateway_id=gateway_id,
            org_id="org-alpha",
            site_id="site-munich-1",
            upstream_url=upstream_url,
            wal=wal2,
            targets=targets,
        )
        await agent2.probe_local_health()
        s2 = await agent2.sync_once()
        wal2.close()
        return {"sync1": s1, "offline_drop": s_drop, "recovered_sync": s2}


def build_adapter_app() -> FastAPI:
    app = FastAPI(title="SensiOS Community Acceptance Helper Server")
    state: dict[str, Any] = {"health_ok": True, "step_mode": "ok", "pose_x": 0.0}

    @app.get("/_control/ping")
    async def ping() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/_control/mode")
    async def set_mode(health_ok: bool = True, step_mode: str = "ok") -> dict[str, Any]:
        state["health_ok"] = health_ok
        state["step_mode"] = step_mode
        return state

    @app.post("/_control/edge-sync")
    async def trigger_edge_sync(body: EdgeTriggerBody) -> dict[str, Any]:
        return await _run_edge_cycle(
            upstream_url=body.upstream_url,
            adapter_url=body.adapter_url,
            robot_id=body.robot_id,
            gateway_id=body.gateway_id,
            phase=body.phase,
        )

    @app.get("/v1/health")
    async def health() -> dict[str, Any]:
        if not state["health_ok"]:
            raise HTTPException(status_code=503, detail="Simulated adapter outage")
        return AdapterHealthResponse(
            adapter_id="adp-ros2_lyrical",
            adapter_version="1.0.0",
            middleware=MiddlewareKind.ROS2_LYRICAL,
            ros_ok=True,
            active_health_ping_ok=True,
            freshness_ms=15,
            estop_asserted="false",
            pose=[float(state["pose_x"]), 0.0, 0.0],
        ).model_dump(mode="json")

    @app.post("/v1/steps/execute")
    async def execute_step(req: AdapterExecuteRequest) -> dict[str, Any]:
        if state["step_mode"] == "fail_502":
            raise HTTPException(status_code=502, detail="Simulated mid-flight adapter drop")
        state["pose_x"] = float(state["pose_x"]) + 1.5
        return AdapterStepStatusResponse(
            step_correlation_id=req.envelope.step_correlation_id,
            state=MissionState.SUCCEEDED,
            message="Acceptance adapter executed bounded motion",
            pose=[float(state["pose_x"]), 0.0, 0.0],
            postcondition_met=True,
        ).model_dump(mode="json")

    @app.get("/v1/steps/{correlation_id}")
    async def step_status(correlation_id: str) -> dict[str, Any]:
        return AdapterStepStatusResponse(
            step_correlation_id=correlation_id,
            state=MissionState.OUTCOME_UNKNOWN
            if state["step_mode"] == "fail_502"
            else MissionState.SUCCEEDED,
            message="Adapter step query",
            postcondition_met=None if state["step_mode"] == "fail_502" else True,
        ).model_dump(mode="json")

    @app.post("/v1/steps/{correlation_id}/cancel")
    async def cancel_step(correlation_id: str, reason: str = "cancel") -> dict[str, Any]:
        return AdapterCancelResponse(
            step_correlation_id=correlation_id,
            cancelled=True,
            terminal_state=MissionState.CANCELLED,
            message=reason,
        ).model_dump(mode="json")

    return app


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    p_adp = sub.add_parser("adapter-server")
    p_adp.add_argument("--port", type=int, default=29331)

    args = p.parse_args()
    if args.cmd == "adapter-server":
        uvicorn.run(
            build_adapter_app(),
            host="127.0.0.1",
            port=args.port,
            log_level="warning",
        )


if __name__ == "__main__":
    main()
