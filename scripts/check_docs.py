#!/usr/bin/env python3
"""Verify internal Markdown links, headings anchors, and doc accuracy invariants."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)


def _slugify(title: str) -> str:
    s = title.strip().lower()
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"[^\w\s-]", "", s)
    return s.replace(" ", "-")


def main() -> int:
    md_files = sorted(
        {
            p
            for p in [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")]
            if p.is_file()
        }
    )
    if not md_files:
        print("No markdown files found.", file=sys.stderr)
        return 1

    anchors_cache: dict[Path, set[str]] = {}

    def get_anchors(path: Path) -> set[str]:
        if path not in anchors_cache:
            txt = path.read_text(encoding="utf-8")
            seen: dict[str, int] = {}
            out: set[str] = set()
            for m in HEADING_RE.finditer(txt):
                base = _slugify(m.group(2))
                count = seen.get(base, 0)
                slug = base if count == 0 else f"{base}-{count}"
                seen[base] = count + 1
                out.add(slug)
            anchors_cache[path] = out
        return anchors_cache[path]

    errors: list[str] = []
    checked_links = 0

    for md in md_files:
        rel = md.relative_to(ROOT).as_posix()
        text = md.read_text(encoding="utf-8")
        if re.search(r"/home/[a-zA-Z0-9._-]+/", text):
            errors.append(f"Workstation path leak in {rel}")
        # Strip fenced code blocks before scanning links
        stripped = re.sub(r"```[\s\S]*?```", "", text)
        for m in LINK_RE.finditer(stripped):
            raw_target = m.group(1).strip().split()[0]
            if not raw_target or raw_target.startswith(("http://", "https://", "mailto:", "tel:")):
                continue
            checked_links += 1
            if raw_target.startswith("#"):
                anchor = unquote(raw_target[1:])
                if anchor not in get_anchors(md):
                    errors.append(f"Broken self anchor #{anchor} in {rel}")
                continue
            path_part, _, frag = raw_target.partition("#")
            target_path = (md.parent / unquote(path_part)).resolve()
            if not target_path.exists():
                errors.append(f"Broken link {raw_target} in {rel}")
            elif frag and target_path.is_file() and target_path.suffix == ".md":
                anchor = unquote(frag)
                if anchor not in get_anchors(target_path):
                    errors.append(f"Broken fragment #{anchor} for {raw_target} in {rel}")

    if errors:
        for err in errors:
            print(f"DOC ERROR: {err}", file=sys.stderr)
        return 1
    print(f"Verified {len(md_files)} Markdown files and {checked_links} internal links cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
