"""STDIO transport runner for Sensifai RobotOps MCP Server (`mcp==2.3.0`)."""

from __future__ import annotations

import argparse
import asyncio
import os

from robotops.domain.models import AuthenticatedPrincipal, OrgRole, PrincipalKind
from robotops.mcp.gateway import RobotOpsMCPState, build_mcp_server, sample_robot
from robotops_contracts import MiddlewareKind


def main() -> None:
    parser = argparse.ArgumentParser(prog="robotops-mcp-stdio")
    parser.add_argument("--org-id", default=os.environ.get("ROBOTOPS_ORG_ID", "org-alpha"))
    parser.add_argument("--read-write", action="store_true")
    args = parser.parse_args()

    state = RobotOpsMCPState(read_only=not args.read_write)
    state.register_robot(sample_robot(org_id=args.org_id, middleware=MiddlewareKind.ROS2_LYRICAL))
    state.register_robot(
        sample_robot(
            robot_id="rob-other-org",
            org_id="org-beta",
            middleware=MiddlewareKind.ROS1_NOETIC,
        )
    )
    principal = AuthenticatedPrincipal(
        sub="usr-stdio-operator",
        org_id=args.org_id,
        kind=PrincipalKind.USER,
        role=OrgRole.OPERATOR,
        email="stdio@robotops.local",
    )
    server = build_mcp_server(state=state, stdio_principal=principal)
    asyncio.run(server.run_stdio_async())


if __name__ == "__main__":
    main()
