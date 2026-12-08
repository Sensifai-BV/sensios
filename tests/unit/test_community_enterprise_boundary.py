"""Automated boundary and repository hygiene tests for SensiOS Community Core."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from robotops_contracts import (
    export_json_schemas,
    export_typescript_contracts,
)

ROOT = Path(__file__).resolve().parents[2]
HOME_PATH_RE = re.compile(r"/home/[a-zA-Z0-9._-]+/")


def test_community_repo_contains_no_enterprise_package_or_coupling() -> None:
    assert importlib.util.find_spec("robotops_enterprise") is None
    assert not (ROOT / "enterprise").exists()
    assert not (ROOT / "deploy" / "Dockerfile.enterprise").exists()
    assert not (ROOT / "deploy" / "enterprise").exists()

    for tree in ("packages", "sdk", "services", "adapters", "web/src"):
        base = ROOT / tree
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix not in {".py", ".ts", ".tsx", ".css"}:
                continue
            text = path.read_text(encoding="utf-8")
            assert "robotops_enterprise" not in text, f"Unexpected enterprise ref in {path}"
            assert "deploy/enterprise" not in text, f"Unexpected enterprise path ref in {path}"


def test_community_repo_free_of_workstation_paths_gpl_or_excluded_mirrors() -> None:
    forbidden = (
        "arvancloud",
        "kokoro_voice",
        "phonemizer",
        "espeak-ng",
        "@affectui/pro",
    )
    internal_re = re.compile(
        r"(?:chat[-_ ]history|reading[-_ ]notes|original[-_ ]research|"
        r"source[-_ ]register|execution[-_ ]manifest|agent[-_ ]report|"
        r"internal[-_ ]research|private[-_ ]notes|competitor[-_ ]intelligence|"
        r"evidence[-_ ]ledger|docs/planning/|\bPhase\s*1[0-9]\b|"
        r"\b(?:DEC|DR|BLK|TASK|TEST|TX)-\d+\b|\bR-01\d\b)"
    )
    rel_dirs = (
        "packages",
        "sdk",
        "services",
        "adapters",
        "web/src",
        "deploy",
        "docs",
        "tests",
    )
    for rel_dir in rel_dirs:
        base = ROOT / rel_dir
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix in {".pyc", ".png", ".mcap", ".db"}:
                continue
            if path == Path(__file__).resolve():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert not HOME_PATH_RE.search(text), f"Workstation /home/ path in {path}"
            assert not internal_re.search(text), f"Internal planning/research marker in {path}"
            if rel_dir != "docs":
                for token in forbidden:
                    assert token not in text, f"Forbidden token {token!r} found in {path}"


def test_checked_in_contracts_match_code_generators(tmp_path: Path) -> None:
    schemas_out = export_json_schemas(tmp_path / "schemas")
    schemas_dir = ROOT / "packages" / "contracts" / "schemas"
    for generated_path in schemas_out:
        checked_in = schemas_dir / generated_path.name
        assert checked_in.read_text(encoding="utf-8") == generated_path.read_text(
            encoding="utf-8"
        ), f"Schema drift detected for {generated_path.name}"

    ts_gen = export_typescript_contracts(tmp_path / "contracts.ts")
    ts_actual = (ROOT / "packages" / "contracts" / "ts" / "contracts.ts").read_text(
        encoding="utf-8"
    )
    assert ts_actual == ts_gen.read_text(encoding="utf-8")
