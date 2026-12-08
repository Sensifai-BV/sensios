"""Integration tests: Edge Gateway SIGKILL SQLite WAL recovery, TLS 1.3 mTLS & fencing."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import socket
import subprocess
import sys
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from robotops.iam.isolation import verify_spiffe_mtls_org
from robotops_contracts import (
    AdapterExecuteRequest,
    ClockSource,
    MiddlewareKind,
    MissionState,
    OperationalEnvelope,
    StepEnvelope,
)
from robotops_edge import (
    EdgeGatewayAgent,
    EdgeWALStore,
    LocalAdapterTarget,
    StaleFencingTokenError,
    build_mtls_client_ssl_context,
    extract_spiffe_san_uris,
    generate_test_spiffe_pki,
)
from robotops_edge.mtls import build_mtls_server_ssl_context


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_edge_wal_survives_sigkill_and_enforces_fencing_tokens(tmp_path: Path) -> None:
    db_path = tmp_path / "edge-crash.db"
    script = f"""
import time
from pathlib import Path
from robotops_edge.wal_store import EdgeWALStore

wal = EdgeWALStore(Path({str(db_path)!r}))
wal.claim_or_advance_lease(
    robot_id="rob-1", org_id="org-alpha", fencing_token=10, holder="mission:m10"
)
wal.enqueue_outbox(
    org_id="org-alpha",
    site_id="site-1",
    robot_id="rob-1",
    kind="telemetry.health",
    payload={{"seq_tag": "before_sigkill_1"}},
    idempotency_key="idem-1",
)
wal.enqueue_outbox(
    org_id="org-alpha",
    site_id="site-1",
    robot_id="rob-1",
    kind="step.evidence",
    payload={{"seq_tag": "before_sigkill_2"}},
    idempotency_key="idem-2",
)
print("READY", flush=True)
time.sleep(30)
"""
    proc = subprocess.Popen(
        [sys.executable, "-c", script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        ready = proc.stdout.readline().strip()
        assert ready == "READY"
        os.kill(proc.pid, signal.SIGKILL)
        proc.wait(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()

    wal_recovered = EdgeWALStore(db_path)
    try:
        pending = wal_recovered.pending_outbox()
        assert [p.idempotency_key for p in pending] == ["idem-1", "idem-2"]
        assert wal_recovered.get_current_fencing_token("rob-1") == 10
        with pytest.raises(StaleFencingTokenError):
            wal_recovered.claim_or_advance_lease(
                robot_id="rob-1", org_id="org-alpha", fencing_token=9, holder="stale-worker"
            )
    finally:
        wal_recovered.close()


async def test_edge_outbound_tls13_mtls_zero_listeners_and_offline_replay(
    tmp_path: Path,
) -> None:
    pki = generate_test_spiffe_pki(
        tmp_path / "pki",
        org_id="org-alpha",
        site_id="site-1",
        gateway_id="gw-edge-01",
    )
    server_ssl = build_mtls_server_ssl_context(
        ca_cert_path=pki.ca_cert_path,
        server_cert_path=pki.server_cert_path,
        server_key_path=pki.server_key_path,
    )
    client_ssl = build_mtls_client_ssl_context(
        ca_cert_path=pki.ca_cert_path,
        client_cert_path=pki.client_cert_path,
        client_key_path=pki.client_key_path,
    )

    adapter_port = _free_port()
    upstream_port = _free_port()
    exec_calls: list[str] = []

    class _AdapterHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            if self.path == "/v1/health":
                body = json.dumps(
                    {
                        "adapter_id": "adp-test",
                        "adapter_version": "1.0.0",
                        "middleware": MiddlewareKind.ROS2_LYRICAL.value,
                        "ros_ok": True,
                        "active_health_ping_ok": True,
                        "freshness_ms": 15,
                        "estop_asserted": "false",
                        "capabilities": ["nav@1.0.0"],
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            data = json.loads(raw.decode())
            if self.path == "/v1/steps/execute":
                corr = data["envelope"]["step_correlation_id"]
                exec_calls.append(corr)
                body = json.dumps(
                    {
                        "step_correlation_id": corr,
                        "state": MissionState.SUCCEEDED.value,
                        "message": "ok",
                        "postcondition_met": True,
                        "evidence": {"from": "adapter"},
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

    adp_srv = ThreadingHTTPServer(("127.0.0.1", adapter_port), _AdapterHandler)
    adp_thread = threading.Thread(target=adp_srv.serve_forever, daemon=True)
    adp_thread.start()

    wal = EdgeWALStore(tmp_path / "agent-wal.db")
    agent = EdgeGatewayAgent(
        gateway_id="gw-edge-01",
        org_id="org-alpha",
        site_id="site-1",
        upstream_url=f"https://127.0.0.1:{upstream_port}",
        wal=wal,
        targets={
            "rob-1": LocalAdapterTarget(
                robot_id="rob-1",
                adapter_base_url=f"http://127.0.0.1:{adapter_port}",
                envelope=OperationalEnvelope(
                    max_linear_mps=1.5, max_angular_rps=2.0, mux_cmd_topic="/kb_teleop/cmd_vel"
                ),
            )
        },
        ssl_context=client_ssl,
    )

    try:
        # Offline operation while upstream unreachable
        await agent.probe_local_health()
        wal.enqueue_outbox(
            org_id="org-alpha",
            site_id="site-1",
            robot_id="rob-1",
            kind="telemetry.heartbeat",
            payload={"bat": 88.5, "ts": datetime.now(UTC).isoformat()},
            idempotency_key="offline-evt-1",
        )
        res_offline = await agent.sync_once()
        assert res_offline["online"] is False
        assert len(wal.pending_outbox()) >= 2

        observed_spiffe: list[str] = []
        observed_tls_versions: list[str] = []
        observed_events: list[dict[str, Any]] = []
        queued_commands = [
            AdapterExecuteRequest(
                envelope=StepEnvelope(
                    mission_id="msn-edge-1",
                    step_id="step-1",
                    step_correlation_id="corr-edge-sync-1",
                    fencing_token=15,
                    robot_id="rob-1",
                    org_id="org-alpha",
                    workspace_id="ws-sim",
                    site_id="site-1",
                    capability_id="nav@1.0.0",
                    idempotent=False,
                    params={"linear_mps": 0.4},
                    timeout_s=5.0,
                    max_stale_ms=2000,
                    clock_source=ClockSource.WALL,
                    mux_cmd_topic="/kb_teleop/cmd_vel",
                )
            ).model_dump(mode="json")
        ]

        async def _handle_mtls_client(
            reader: asyncio.StreamReader, writer: asyncio.StreamWriter
        ) -> None:
            ssl_obj = writer.get_extra_info("ssl_object")
            assert ssl_obj is not None
            observed_tls_versions.append(str(ssl_obj.version()))
            der = ssl_obj.getpeercert(binary_form=True)
            assert der is not None
            uris = extract_spiffe_san_uris(der, is_der=True)
            assert uris
            verify_spiffe_mtls_org(
                san_uri=uris[0], expected_org_id="org-alpha", expected_site_id="site-1"
            )
            observed_spiffe.extend(uris)

            raw_req = await reader.readuntil(b"\r\n\r\n")
            headers_text = raw_req.decode("latin1")
            content_len = 0
            for line in headers_text.splitlines():
                if line.lower().startswith("content-length:"):
                    content_len = int(line.split(":", 1)[1].strip())
            body_bytes = await reader.readexactly(content_len) if content_len > 0 else b"{}"
            payload = json.loads(body_bytes.decode())
            observed_events.extend(payload.get("events", []))
            acked_seqs = [int(e["seq"]) for e in payload.get("events", [])]
            cmds = list(queued_commands)
            queued_commands.clear()
            resp_body = json.dumps({"acked_seqs": acked_seqs, "commands": cmds}).encode()
            writer.write(
                (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(resp_body)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                + resp_body
            )
            await writer.drain()
            writer.close()

        mtls_srv = await asyncio.start_server(
            _handle_mtls_client,
            host="127.0.0.1",
            port=upstream_port,
            ssl=server_ssl,
        )
        try:
            res_online = await agent.sync_once()
            assert res_online["online"] is True, res_online
            assert res_online["acked"] >= 2
            assert res_online["dispatched"] == 1
            assert exec_calls == ["corr-edge-sync-1"]
            assert wal.get_current_fencing_token("rob-1") == 15
            assert observed_tls_versions and observed_tls_versions[0] == "TLSv1.3"
            assert observed_spiffe == [pki.client_spiffe_uri]

            res_second = await agent.sync_once()
            assert res_second["online"] is True
            assert wal.pending_outbox() == []
            assert any(e["idempotency_key"] == "offline-evt-1" for e in observed_events)

            with pytest.raises(StaleFencingTokenError):
                await agent.execute_local_step(
                    AdapterExecuteRequest(
                        envelope=StepEnvelope(
                            mission_id="msn-stale",
                            step_id="step-stale",
                            step_correlation_id="corr-stale-1234",
                            fencing_token=14,
                            robot_id="rob-1",
                            org_id="org-alpha",
                            workspace_id="ws-sim",
                            site_id="site-1",
                            capability_id="nav@1.0.0",
                            idempotent=False,
                            params={"linear_mps": 0.4},
                            timeout_s=5.0,
                            max_stale_ms=2000,
                        )
                    )
                )
        finally:
            mtls_srv.close()
            await mtls_srv.wait_closed()
    finally:
        wal.close()
        await asyncio.to_thread(adp_srv.shutdown)
        adp_srv.server_close()
