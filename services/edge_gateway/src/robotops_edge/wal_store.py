"""Crash-safe SQLite WAL buffer, lease fencing store, and fault recorder for Edge Gateway."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class StaleFencingTokenError(RuntimeError):
    """Raised whenever an incoming command carries an obsolete fencing token."""


@dataclass(frozen=True)
class OutboxRecord:
    seq: int
    event_id: str
    org_id: str
    site_id: str
    robot_id: str
    kind: str
    payload: dict[str, Any]
    idempotency_key: str
    created_at: str


class EdgeWALStore:
    """Persistent Zone 2 SQLite store with WAL mode and synchronous=FULL."""

    def __init__(self, db_path: Path | str) -> None:
        self._path = Path(db_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._path), isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._configure()

    def _configure(self) -> None:
        cur = self._conn.cursor()
        cur.execute("PRAGMA journal_mode = WAL;")
        cur.execute("PRAGMA synchronous = FULL;")
        cur.execute("PRAGMA busy_timeout = 5000;")
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS outbox_events (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                org_id TEXT NOT NULL,
                site_id TEXT NOT NULL,
                robot_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                acked_at TEXT
            );

            CREATE TABLE IF NOT EXISTS robot_leases (
                robot_id TEXT PRIMARY KEY,
                org_id TEXT NOT NULL,
                lease_id TEXT NOT NULL,
                fencing_token INTEGER NOT NULL,
                holder TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS edge_executions (
                step_correlation_id TEXT PRIMARY KEY,
                mission_id TEXT NOT NULL,
                robot_id TEXT NOT NULL,
                fencing_token INTEGER NOT NULL,
                state TEXT NOT NULL,
                result_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS fault_records (
                fault_id TEXT PRIMARY KEY,
                org_id TEXT NOT NULL,
                robot_id TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                context_json TEXT NOT NULL,
                recorded_at TEXT NOT NULL
            );
            """
        )

    def close(self) -> None:
        self._conn.close()

    def claim_or_advance_lease(
        self,
        *,
        robot_id: str,
        org_id: str,
        fencing_token: int,
        holder: str,
        lease_id: str | None = None,
    ) -> int:
        """Accept strictly >= fencing_token (or advance higher) and persist atomically."""
        now = datetime.now(UTC).isoformat()
        with self._conn:
            row = self._conn.execute(
                "SELECT fencing_token, org_id FROM robot_leases WHERE robot_id = ?",
                (robot_id,),
            ).fetchone()
            if row is not None:
                if str(row["org_id"]) != org_id:
                    raise StaleFencingTokenError(
                        f"Robot {robot_id} belongs to different org {row['org_id']!r}"
                    )
                current = int(row["fencing_token"])
                if fencing_token < current:
                    raise StaleFencingTokenError(
                        f"Stale fencing token {fencing_token} < active {current}"
                    )
            self._conn.execute(
                """
                INSERT INTO robot_leases (
                    robot_id, org_id, lease_id, fencing_token, holder, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(robot_id) DO UPDATE SET
                    lease_id = excluded.lease_id,
                    fencing_token = excluded.fencing_token,
                    holder = excluded.holder,
                    updated_at = excluded.updated_at
                """,
                (
                    robot_id,
                    org_id,
                    lease_id or f"lease-{uuid.uuid4().hex[:10]}",
                    fencing_token,
                    holder,
                    now,
                ),
            )
        return fencing_token

    def get_current_fencing_token(self, robot_id: str) -> int:
        row = self._conn.execute(
            "SELECT fencing_token FROM robot_leases WHERE robot_id = ?", (robot_id,)
        ).fetchone()
        return int(row["fencing_token"]) if row is not None else 0

    def enqueue_outbox(
        self,
        *,
        org_id: str,
        site_id: str,
        robot_id: str,
        kind: str,
        payload: dict[str, Any],
        idempotency_key: str,
    ) -> int:
        """Persist event idempotently to WAL before returning sequence number."""
        event_id = f"evt-{uuid.uuid4().hex[:12]}"
        now = datetime.now(UTC).isoformat()
        with self._conn:
            existing = self._conn.execute(
                "SELECT seq FROM outbox_events WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                return int(existing["seq"])
            cur = self._conn.execute(
                """
                INSERT INTO outbox_events (
                    event_id, org_id, site_id, robot_id, kind,
                    payload_json, idempotency_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    org_id,
                    site_id,
                    robot_id,
                    kind,
                    json.dumps(payload, sort_keys=True),
                    idempotency_key,
                    now,
                ),
            )
            return int(cur.lastrowid or 0)

    def pending_outbox(self, *, limit: int = 100) -> list[OutboxRecord]:
        rows = self._conn.execute(
            """
            SELECT seq, event_id, org_id, site_id, robot_id, kind,
                   payload_json, idempotency_key, created_at
            FROM outbox_events
            WHERE acked_at IS NULL
            ORDER BY seq ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            OutboxRecord(
                seq=int(r["seq"]),
                event_id=str(r["event_id"]),
                org_id=str(r["org_id"]),
                site_id=str(r["site_id"]),
                robot_id=str(r["robot_id"]),
                kind=str(r["kind"]),
                payload=dict(json.loads(str(r["payload_json"]))),
                idempotency_key=str(r["idempotency_key"]),
                created_at=str(r["created_at"]),
            )
            for r in rows
        ]

    def mark_acked(self, seq_ids: list[int]) -> int:
        if not seq_ids:
            return 0
        now = datetime.now(UTC).isoformat()
        with self._conn:
            placeholders = ",".join("?" for _ in seq_ids)
            cur = self._conn.execute(
                f"UPDATE outbox_events SET acked_at = ? "  # noqa: S608
                f"WHERE seq IN ({placeholders}) AND acked_at IS NULL",
                [now, *seq_ids],
            )
            return int(cur.rowcount)

    def record_execution(
        self,
        *,
        step_correlation_id: str,
        mission_id: str,
        robot_id: str,
        fencing_token: int,
        state: str,
        result: dict[str, Any],
    ) -> None:
        now = datetime.now(UTC).isoformat()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO edge_executions (
                    step_correlation_id, mission_id, robot_id,
                    fencing_token, state, result_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(step_correlation_id) DO UPDATE SET
                    state = excluded.state,
                    result_json = excluded.result_json,
                    updated_at = excluded.updated_at
                """,
                (
                    step_correlation_id,
                    mission_id,
                    robot_id,
                    fencing_token,
                    state,
                    json.dumps(result, sort_keys=True),
                    now,
                ),
            )

    def get_execution(self, step_correlation_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT result_json FROM edge_executions WHERE step_correlation_id = ?",
            (step_correlation_id,),
        ).fetchone()
        return dict(json.loads(str(row["result_json"]))) if row is not None else None

    def record_fault(
        self,
        *,
        org_id: str,
        robot_id: str,
        severity: str,
        message: str,
        context: dict[str, Any] | None = None,
    ) -> str:
        fault_id = f"flt-{uuid.uuid4().hex[:10]}"
        now = datetime.now(UTC).isoformat()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO fault_records (
                    fault_id, org_id, robot_id, severity, message, context_json, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fault_id,
                    org_id,
                    robot_id,
                    severity,
                    message,
                    json.dumps(context or {}, sort_keys=True),
                    now,
                ),
            )
        return fault_id

    def list_faults(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT fault_id, org_id, robot_id, severity, message, recorded_at "
            "FROM fault_records ORDER BY recorded_at ASC"
        ).fetchall()
        return [dict(r) for r in rows]
