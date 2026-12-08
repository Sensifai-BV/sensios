"""MCAP flight-recorder serialization, CRC-verified reading & bounded NVMe ring-buffer."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mcap.reader import make_reader
from mcap.writer import Writer

TELEMETRY_SCHEMA_JSON = json.dumps(
    {
        "type": "object",
        "properties": {
            "robot_id": {"type": "string"},
            "org_id": {"type": "string"},
            "seq": {"type": "integer"},
            "pose": {"type": "array", "items": {"type": "number"}},
            "clock_ns": {"type": "integer"},
        },
        "required": ["robot_id", "org_id", "seq"],
    }
).encode("utf-8")


@dataclass(frozen=True)
class MCAPRecordResult:
    path: Path
    message_count: int
    size_bytes: int
    sha256: str


def record_telemetry_mcap(
    *,
    output_path: Path,
    topic: str,
    records: list[dict[str, Any]],
) -> MCAPRecordResult:
    """Write CRC-integrity MCAP binary recording and return exact size and SHA-256."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    base_ns = int(datetime.now(UTC).timestamp() * 1_000_000_000)
    with output_path.open("wb") as fh:
        writer = Writer(fh)
        writer.start(profile="robotops", library="robotops-telemetry-worker/1.0.0")
        schema_id = writer.register_schema(
            name="robotops.telemetry.Frame",
            encoding="jsonschema",
            data=TELEMETRY_SCHEMA_JSON,
        )
        channel_id = writer.register_channel(
            topic=topic,
            message_encoding="json",
            schema_id=schema_id,
        )
        for idx, rec in enumerate(records):
            log_ns = int(rec.get("clock_ns") or (base_ns + idx * 100_000_000))
            writer.add_message(
                channel_id=channel_id,
                log_time=log_ns,
                publish_time=log_ns,
                data=json.dumps(rec, sort_keys=True).encode("utf-8"),
                sequence=idx,
            )
        writer.finish()  # type: ignore[no-untyped-call]

    raw = output_path.read_bytes()
    return MCAPRecordResult(
        path=output_path,
        message_count=len(records),
        size_bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
    )


def read_mcap_messages(path: Path) -> list[dict[str, Any]]:
    """Read MCAP recording with strict CRC verification and decode JSON payloads."""
    out: list[dict[str, Any]] = []
    with path.open("rb") as fh:
        reader = make_reader(fh, validate_crcs=True)
        for _schema, channel, message in reader.iter_messages():
            out.append(
                {
                    "topic": channel.topic,
                    "log_time": message.log_time,
                    "sequence": message.sequence,
                    "payload": json.loads(message.data.decode("utf-8")),
                }
            )
    return out


class RingBufferSpool:
    """Hard-capped local NVMe ring buffer evicting oldest segments cleanly before ENOSPC."""

    def __init__(
        self,
        *,
        spool_dir: Path,
        max_bytes: int = 100_000_000,
        max_files: int = 500,
    ) -> None:
        self.spool_dir = spool_dir
        self.max_bytes = max_bytes
        self.max_files = max_files
        self.spool_dir.mkdir(parents=True, exist_ok=True)

    def write_segment(self, filename: str, data: bytes) -> tuple[Path, list[Path]]:
        """Persist new MCAP/log segment and evict oldest files if caps exceeded."""
        target = self.spool_dir / filename
        target.write_bytes(data)
        evicted: list[Path] = []
        segments = sorted(
            [p for p in self.spool_dir.iterdir() if p.is_file()],
            key=lambda p: (p.stat().st_mtime_ns, p.name),
        )
        total_bytes = sum(p.stat().st_size for p in segments)
        while len(segments) > 1 and (
            len(segments) > self.max_files or total_bytes > self.max_bytes
        ):
            oldest = segments.pop(0)
            if oldest == target:
                continue
            sz = oldest.stat().st_size
            oldest.unlink()
            total_bytes -= sz
            evicted.append(oldest)
        return target, evicted

    def list_segments(self) -> list[Path]:
        return sorted(
            [p for p in self.spool_dir.iterdir() if p.is_file()],
            key=lambda p: p.name,
        )
