"""CLI entrypoint for Zone 2 Edge Gateway."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path

from robotops_contracts import OperationalEnvelope
from robotops_edge.mtls import build_mtls_client_ssl_context
from robotops_edge.supervisor import EdgeGatewayAgent, LocalAdapterTarget
from robotops_edge.wal_store import EdgeWALStore


async def _run_loop(args: argparse.Namespace) -> None:
    wal = EdgeWALStore(Path(args.wal_path))
    ssl_ctx: bool | object = True
    if args.ca_cert and args.client_cert and args.client_key:
        ssl_ctx = build_mtls_client_ssl_context(
            ca_cert_path=Path(args.ca_cert),
            client_cert_path=Path(args.client_cert),
            client_key_path=Path(args.client_key),
        )
    targets = {
        args.robot_id: LocalAdapterTarget(
            robot_id=args.robot_id,
            adapter_base_url=args.adapter_url,
            envelope=OperationalEnvelope(max_linear_mps=1.5, max_angular_rps=2.0),
        )
    }
    agent = EdgeGatewayAgent(
        gateway_id=args.gateway_id,
        org_id=args.org_id,
        site_id=args.site_id,
        upstream_url=args.upstream_url,
        wal=wal,
        targets=targets,
        ssl_context=ssl_ctx,  # type: ignore[arg-type]
    )
    try:
        while True:
            await agent.probe_local_health()
            res = await agent.sync_once()
            if args.once:
                print(json.dumps(res))
                break
            await asyncio.sleep(args.interval_s)
    finally:
        wal.close()


def cli() -> None:
    parser = argparse.ArgumentParser(prog="robotops-edge")
    parser.add_argument("--gateway-id", default=os.environ.get("ROBOTOPS_GATEWAY_ID", "gw-01"))
    parser.add_argument("--org-id", default=os.environ.get("ROBOTOPS_ORG_ID", "org-alpha"))
    parser.add_argument("--site-id", default=os.environ.get("ROBOTOPS_SITE_ID", "site-1"))
    parser.add_argument(
        "--upstream-url",
        default=os.environ.get("ROBOTOPS_UPSTREAM_URL", "https://127.0.0.1:8443"),
    )
    parser.add_argument(
        "--adapter-url",
        default=os.environ.get("ROBOTOPS_ADAPTER_URL", "http://127.0.0.1:19220"),
    )
    parser.add_argument("--robot-id", default=os.environ.get("ROBOTOPS_ROBOT_ID", "rob-1"))
    parser.add_argument("--wal-path", default="./edge-wal.db")
    parser.add_argument("--ca-cert", default=None)
    parser.add_argument("--client-cert", default=None)
    parser.add_argument("--client-key", default=None)
    parser.add_argument("--interval-s", type=float, default=2.0)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    asyncio.run(_run_loop(args))


if __name__ == "__main__":
    cli()
