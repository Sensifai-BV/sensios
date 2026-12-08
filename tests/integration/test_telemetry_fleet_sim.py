"""Integration tests: MCAP+SeaweedFS S3, Fleet Interop, Sim & Weights."""

from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from robotops_adapter_sdk import run_adapter_conformance_suite
from robotops_contracts import MiddlewareKind
from robotops_fleet import (
    ISO21423InteropAdapter,
    OpenRMFInteropAdapter,
    VDA5050v3InteropAdapter,
    get_fleet_protocol_descriptor,
)
from robotops_sim import (
    SimScenarioSpec,
    UnsafeModelWeightError,
    run_kinematics_scenario,
    validate_safetensors_artifact,
)
from robotops_telemetry import (
    OrgIsolatedObjectArchive,
    RingBufferSpool,
    S3SigV4Config,
    read_mcap_messages,
)

S3_PORT = 28333
ROOT_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def seaweedfs_s3_url() -> Iterator[str]:
    cname = f"robotops-test-s3-{uuid.uuid4().hex[:8]}"
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            cname,
            "-p",
            f"127.0.0.1:{S3_PORT}:8333",
            "chrislusf/seaweedfs:latest",
            "server",
            "-s3",
            "-s3.port=8333",
        ],
        check=True,
        capture_output=True,
    )
    try:
        base_url = f"http://127.0.0.1:{S3_PORT}"
        deadline = time.monotonic() + 30.0
        ready = False
        while time.monotonic() < deadline:
            try:
                with httpx.Client(trust_env=False, timeout=2.0) as client:
                    resp = client.get(f"{base_url}/")
                    if resp.status_code in {200, 403, 404}:
                        ready = True
                        break
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        if not ready:
            raise RuntimeError("SeaweedFS S3 server did not become ready")
        yield base_url
    finally:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)


async def test_telemetry_mcap_ring_buffer_and_seaweedfs_org_isolation(
    tmp_path: Path, seaweedfs_s3_url: str
) -> None:
    # 1. Generate deterministic kinematics trajectory + real MCAP file
    sim_res = run_kinematics_scenario(
        SimScenarioSpec(
            scenario_id="scn-nav-01",
            org_id="org-alpha",
            robot_id="rob-alpha-1",
            target_x_m=2.0,
            target_y_m=1.5,
            linear_speed_mps=1.0,
        ),
        artifact_dir=tmp_path / "sim_artifacts",
    )
    assert sim_res.passed is True
    assert sim_res.mcap_path is not None and sim_res.mcap_sha256 is not None
    msgs = read_mcap_messages(sim_res.mcap_path)
    assert len(msgs) >= 10
    assert msgs[-1]["payload"]["org_id"] == "org-alpha"

    # 2. NVMe bounded RingBufferSpool evicts oldest segments cleanly under disk cap
    spool = RingBufferSpool(spool_dir=tmp_path / "spool", max_bytes=2000, max_files=3)
    for i in range(6):
        spool.write_segment(f"seg-{i:02d}.mcap", b"x" * 700)
    assert len(spool.list_segments()) <= 2

    # 3. Upload & read back from real Chrislusf SeaweedFS S3 with strict org isolation
    archive = OrgIsolatedObjectArchive(
        s3=S3SigV4Config(endpoint_url=seaweedfs_s3_url, bucket="robotops-telemetry")
    )
    await archive.ensure_s3_bucket()
    mcap_bytes = sim_res.mcap_path.read_bytes()
    uri = await archive.put_object(
        caller_org_id="org-alpha",
        site_id="site-1",
        robot_id="rob-alpha-1",
        filename="scn-nav-01.mcap",
        data=mcap_bytes,
    )
    assert uri == "s3://robotops-telemetry/orgs/org-alpha/sites/site-1/robots/rob-alpha-1/scn-nav-01.mcap"
    fetched = await archive.get_object(
        caller_org_id="org-alpha",
        object_key="orgs/org-alpha/sites/site-1/robots/rob-alpha-1/scn-nav-01.mcap",
    )
    assert hashlib.sha256(fetched).hexdigest() == sim_res.mcap_sha256

    # Cross-org S3 key read MUST fail deterministically!
    with pytest.raises(PermissionError, match="Tenant isolation blocked"):
        await archive.get_object(
            caller_org_id="org-beta",
            object_key="orgs/org-alpha/sites/site-1/robots/rob-alpha-1/scn-nav-01.mcap",
        )


async def test_fleet_interop_vda5050_iso21423_openrmf_explicitly_non_safety() -> None:
    for mw in (MiddlewareKind.VDA5050_V3, MiddlewareKind.ISO21423, MiddlewareKind.OPEN_RMF):
        desc = get_fleet_protocol_descriptor(mw)
        assert desc.safety_certified is False
        assert "NOT a functional safety certification" in desc.disclaimer

    for adapter, cap in (
        (VDA5050v3InteropAdapter(), "vda5050.navigate@3.0.0"),
        (ISO21423InteropAdapter(), "iso21423.task@1.0.0"),
        (OpenRMFInteropAdapter(), "rmf.go_to_place@1.0.0"),
    ):
        report = await run_adapter_conformance_suite(
            adapter,
            robot_id="rob-fleet-1",
            org_id="org-alpha",
            workspace_id="ws-sim",
            site_id="site-1",
            capability_id=cap,
            safe_params={"x_m": 2.0, "y_m": 1.0, "linear_mps": 0.5},
        )
        assert report.all_passed, [c for c in report.checks if not c.passed]


def test_safetensors_weight_guard_and_frasky_gazebo_container(tmp_path: Path) -> None:
    # 1. Reject .pt, pickle bytes, ZIP bytes even if renamed to .safetensors
    bad_pt = tmp_path / "policy.pt"
    bad_pt.write_bytes(b"PK\x03\x04pytorch-pickle")
    with pytest.raises(UnsafeModelWeightError):
        validate_safetensors_artifact(bad_pt)

    disguised = tmp_path / "sneaky.safetensors"
    disguised.write_bytes(b"\x80\x04\x95fake-pickle-opcodes")
    with pytest.raises(UnsafeModelWeightError, match="magic bytes"):
        validate_safetensors_artifact(disguised)

    # 2. Accept valid .safetensors format
    header = json.dumps({"w": {"dtype": "F32", "shape": [2], "data_offsets": [0, 8]}}).encode()
    valid_st = tmp_path / "good_policy.safetensors"
    valid_st.write_bytes(struct.pack("<Q", len(header)) + header + (b"\x00" * 8))
    parsed = validate_safetensors_artifact(valid_st)
    assert "w" in parsed

    # 3. Verify real headless Gazebo / Frasky simulation image presence in local runtime
    probe = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "frasky_test:latest",
            "bash",
            "-lc",
            "command -v gzserver || command -v gazebo || command -v roscore",
        ],
        capture_output=True,
        text=True,
    )
    assert probe.returncode == 0, probe.stderr
