"""Sensifai RobotOps Community CLI (`robotops`) entrypoint."""

from __future__ import annotations

import argparse
import asyncio
import json
import os

import uvicorn

from robotops.api.app import create_control_app
from robotops.api.sandbox import create_seeded_sandbox_app
from robotops.config import RobotOpsSettings
from robotops.mcp.stdio_server import main as mcp_stdio_main
from robotops_adapter_sdk import HttpAdapterClient, run_adapter_conformance_suite
from robotops_contracts.conformance import cli_export


def cli() -> None:
    parser = argparse.ArgumentParser(
        prog="robotops", description="Sensifai RobotOps Control Plane CLI"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_serve = sub.add_parser("serve", help="Run Control Plane FastAPI/SSE server")
    p_serve.add_argument("--host", default=os.environ.get("ROBOTOPS_HOST", "127.0.0.1"))
    p_serve.add_argument("--port", type=int, default=int(os.environ.get("ROBOTOPS_PORT", "8000")))
    p_serve.add_argument(
        "--sandbox-seed",
        action="store_true",
        help="Explicit opt-in local dev/E2E sandbox seed mode",
    )

    sub.add_parser("contracts-export", help="Export JSON Schema and TypeScript contracts")

    p_mcp = sub.add_parser("mcp", help="Run Governed MCP Gateway")
    p_mcp.add_argument("--transport", choices=["stdio"], default="stdio")

    p_conf = sub.add_parser("conformance", help="Run SDK conformance check against live adapter")
    p_conf.add_argument("--adapter-url", required=True)
    p_conf.add_argument("--robot-id", default="rob-1")
    p_conf.add_argument("--capability-id", default="nav.navigate_to_pose@1.0.0")

    p_status = sub.add_parser("status", help="Print active edition & contract config")
    p_status.set_defaults(is_status=True)

    args = parser.parse_args()
    if args.cmd == "serve":
        s = RobotOpsSettings()
        if args.sandbox_seed:
            if s.environment == "production":
                raise SystemExit("ERROR: --sandbox-seed is forbidden in production environment")
            app = asyncio.run(create_seeded_sandbox_app())
        else:
            app = create_control_app(settings=s)
        uvicorn.run(app, host=args.host, port=args.port)
    elif args.cmd == "contracts-export":
        cli_export()
    elif args.cmd == "mcp":
        mcp_stdio_main()
    elif args.cmd == "conformance":
        client = HttpAdapterClient(base_url=args.adapter_url, robot_id=args.robot_id)
        rep = asyncio.run(
            run_adapter_conformance_suite(
                client,
                robot_id=args.robot_id,
                org_id="org-alpha",
                workspace_id="ws-sim",
                site_id="site-1",
                capability_id=args.capability_id,
                safe_params={"linear_mps": 0.3, "angular_rps": 0.0},
            )
        )
        print(
            json.dumps(
                {
                    "middleware": rep.middleware.value,
                    "all_passed": rep.all_passed,
                    "checks": [c.__dict__ for c in rep.checks],
                },
                indent=2,
            )
        )
        if not rep.all_passed:
            raise SystemExit(1)
    elif args.cmd == "status":
        s = RobotOpsSettings()
        print(json.dumps({"edition": s.edition, "environment": s.environment}))


if __name__ == "__main__":
    cli()
