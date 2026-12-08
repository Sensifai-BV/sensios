"""Strict `.safetensors`-only ML weight gate rejecting PyTorch pickle / zip archives."""

from __future__ import annotations

import json
import struct
from pathlib import Path


class UnsafeModelWeightError(ValueError):
    """Raised when unsafe model serialization (.pt/.pkl/pickle magic bytes) is submitted."""


FORBIDDEN_EXTENSIONS: frozenset[str] = frozenset(
    {".pt", ".pth", ".pkl", ".pickle", ".bin", ".ckpt", ".joblib", ".dill"}
)


def validate_safetensors_artifact(path: Path) -> dict[str, object]:
    """Validate strictly that file uses safe `.safetensors` binary header format (no pickle)."""
    suffix = path.suffix.lower()
    if suffix in FORBIDDEN_EXTENSIONS or suffix != ".safetensors":
        raise UnsafeModelWeightError(
            f"Unsafe or disallowed weight format {path.name!r}; only .safetensors is permitted"
        )
    raw = path.read_bytes()
    if len(raw) < 10:
        raise UnsafeModelWeightError("Truncated safetensors file")

    # Reject ZIP (PyTorch .pt/.pth) & Python Pickle protocol magic bytes even if renamed.
    if raw.startswith(b"PK\x03\x04") or raw[0] == 0x80:
        raise UnsafeModelWeightError(
            f"Detected forbidden pickle/ZIP magic bytes disguised inside {path.name!r}"
        )

    (header_len,) = struct.unpack("<Q", raw[:8])
    if header_len == 0 or header_len > 10_000_000 or 8 + header_len > len(raw):
        raise UnsafeModelWeightError(f"Invalid safetensors header length {header_len}")

    try:
        header_obj = json.loads(raw[8 : 8 + header_len].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UnsafeModelWeightError(f"Corrupt safetensors JSON header: {exc}") from exc

    if not isinstance(header_obj, dict):
        raise UnsafeModelWeightError("Safetensors header must decode to JSON object")
    return dict(header_obj)
