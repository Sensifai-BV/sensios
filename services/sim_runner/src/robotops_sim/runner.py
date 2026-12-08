"""Deterministic simulation scenario runner producing /clock kinematics & MCAP traces."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from robotops_telemetry import record_telemetry_mcap


class SimScenarioSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scenario_id: str
    org_id: str
    robot_id: str
    target_x_m: float = Field(ge=-100.0, le=100.0)
    target_y_m: float = Field(ge=-100.0, le=100.0)
    linear_speed_mps: float = Field(gt=0.0, le=2.0)
    dt_s: float = Field(default=0.1, gt=0.001, le=1.0)
    max_steps: int = Field(default=200, ge=1, le=10000)


@dataclass(frozen=True)
class SimScenarioResult:
    scenario_id: str
    passed: bool
    steps_executed: int
    final_pose: list[float]
    sim_time_s: float
    mcap_path: Path | None
    mcap_sha256: str | None


def run_kinematics_scenario(
    spec: SimScenarioSpec,
    *,
    artifact_dir: Path | None = None,
) -> SimScenarioResult:
    """Run deterministic 2D unicycle simulation loop with optional MCAP flight trace."""
    x, y, yaw = 0.0, 0.0, 0.0
    frames: list[dict[str, Any]] = []
    steps = 0
    sim_ns = 1_000_000_000

    for step in range(1, spec.max_steps + 1):
        steps = step
        dx = spec.target_x_m - x
        dy = spec.target_y_m - y
        dist = math.hypot(dx, dy)
        if dist < 0.05:
            break
        yaw = math.atan2(dy, dx)
        step_dist = min(dist, spec.linear_speed_mps * spec.dt_s)
        x += math.cos(yaw) * step_dist
        y += math.sin(yaw) * step_dist
        sim_ns += int(spec.dt_s * 1_000_000_000)
        frames.append(
            {
                "robot_id": spec.robot_id,
                "org_id": spec.org_id,
                "seq": step,
                "pose": [round(x, 4), round(y, 4), round(yaw, 4)],
                "clock_ns": sim_ns,
            }
        )

    final_err = math.hypot(spec.target_x_m - x, spec.target_y_m - y)
    mcap_path: Path | None = None
    mcap_sha256: str | None = None
    if artifact_dir is not None:
        mcap_res = record_telemetry_mcap(
            output_path=artifact_dir / f"{spec.scenario_id}.mcap",
            topic="/sim/odom",
            records=frames,
        )
        mcap_path = mcap_res.path
        mcap_sha256 = mcap_res.sha256

    return SimScenarioResult(
        scenario_id=spec.scenario_id,
        passed=final_err < 0.1,
        steps_executed=steps,
        final_pose=[round(x, 4), round(y, 4), round(yaw, 4)],
        sim_time_s=round(steps * spec.dt_s, 3),
        mcap_path=mcap_path,
        mcap_sha256=mcap_sha256,
    )
