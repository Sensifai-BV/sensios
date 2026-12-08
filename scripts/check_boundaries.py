#!/usr/bin/env python3
"""Verify Community/Enterprise isolation, secret hygiene, license rules, and contract sync."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SKIP_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "playwright-report",
    "test-results",
}
TEXT_EXTS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".css",
    ".html",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".md",
    ".sh",
    ".proto",
    ".ini",
    "",
}
SECRET_PATTERNS = (
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{35}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
HOME_PATH_RE = re.compile(r"/home/[a-zA-Z0-9._-]+/")
FORBIDDEN_STRINGS = (
    "arvancloud",
    "robotops_enterprise",
    "phonemizer",
    "espeak-ng",
)
FORBIDDEN_INTERNAL_FILENAME_STEMS = (
    "chat-history",
    "reading-notes",
    "original-research",
    "source-register",
    "execution-manifest",
    "agent-report",
    "internal-research",
    "private-notes",
    "competitor-intelligence",
    "evidence-ledger",
    "source-reference-originals",
)
FORBIDDEN_INTERNAL_CONTENT_RE = re.compile(
    r"(?:"
    r"chat[-_ ]history|reading[-_ ]notes|original[-_ ]research|"
    r"source[-_ ]register|execution[-_ ]manifest|agent[-_ ]report|"
    r"internal[-_ ]research|private[-_ ]notes|competitor[-_ ]intelligence|"
    r"evidence[-_ ]ledger|source-reference-originals|docs/planning/|"
    r"\bPhase\s*1[0-9]\b|\b(?:DEC|DR|BLK|TASK|TEST|TX)-\d+\b|\bR-01\d\b"
    r")"
)
FORBIDDEN_ASSET_EXTS = {
    ".onnx",
    ".ort",
    ".pt",
    ".pth",
    ".safetensors",
    ".gguf",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
}


def main() -> int:
    errors: list[str] = []

    for forbidden_path in (
        "enterprise",
        "deploy/enterprise",
        "deploy/Dockerfile.enterprise",
        "tools/creative_pipeline",
        "docs/planning",
    ):
        if (ROOT / forbidden_path).exists():
            errors.append(f"Excluded path must not exist in sensios: {forbidden_path}")

    for path in ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file():
            continue
        rel_posix = path.relative_to(ROOT).as_posix()
        rel_lower = rel_posix.lower()
        for stem in FORBIDDEN_INTERNAL_FILENAME_STEMS:
            if stem in rel_lower:
                errors.append(f"Internal planning/research filename disallowed: {rel_posix}")
        if path.suffix.lower() in FORBIDDEN_ASSET_EXTS:
            errors.append(
                f"Binary model weight/font disallowed in source repo: {path.relative_to(ROOT)}"
            )
        if path.name.startswith(".env") and path.name != ".env.example":
            errors.append(f"Live env file disallowed in git: {path.relative_to(ROOT)}")
        if path.suffix.lower() not in TEXT_EXTS:
            continue

        rel = rel_posix
        text = path.read_text(encoding="utf-8", errors="ignore")

        for pat in SECRET_PATTERNS:
            if pat.search(text):
                errors.append(f"Potential secret pattern {pat.pattern!r} in {rel}")
        if HOME_PATH_RE.search(text):
            errors.append(f"Workstation path leak matching /home/<user>/ in {rel}")

        if rel not in {
            ".gitignore",
            "scripts/check_boundaries.py",
            "tests/unit/test_community_enterprise_boundary.py",
        }:
            m_internal = FORBIDDEN_INTERNAL_CONTENT_RE.search(text)
            if m_internal:
                errors.append(
                    f"Internal planning/research/tracking token {m_internal.group(0)!r} in {rel}"
                )

        if rel in {
            "scripts/check_boundaries.py",
            "tests/unit/test_community_enterprise_boundary.py",
            "NOTICE",
            "CHANGELOG.md",
            "CONTRIBUTING.md",
            ".github/DEPENDENCY_AND_LICENSE_POLICY.md",
        } or rel.startswith("docs/"):
            continue
        for token in FORBIDDEN_STRINGS:
            if token in text:
                errors.append(f"Forbidden token {token!r} in {rel}")

    pkg_lock = ROOT / "web" / "package-lock.json"
    if pkg_lock.is_file():
        lock = json.loads(pkg_lock.read_text(encoding="utf-8"))
        for pkg_path, meta in lock.get("packages", {}).items():
            if not pkg_path or meta.get("dev"):
                continue
            lic = str(meta.get("license", ""))
            if "GPL" in lic.upper() or "AGPL" in lic.upper():
                errors.append(f"Copyleft runtime npm dependency {pkg_path} license={lic}")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print("Boundary, secret, asset, and license hygiene checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
