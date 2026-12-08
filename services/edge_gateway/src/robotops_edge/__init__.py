"""Sensifai RobotOps Zone 2 Edge Gateway (mTLS outbound-only, SQLite WAL, Lease Fence)."""

from __future__ import annotations

from robotops_edge.mtls import (
    SpiffeCertPair,
    build_mtls_client_ssl_context,
    extract_spiffe_san_uris,
    generate_test_spiffe_pki,
)
from robotops_edge.supervisor import EdgeGatewayAgent, LocalAdapterTarget
from robotops_edge.wal_store import EdgeWALStore, StaleFencingTokenError

__all__ = [
    "EdgeGatewayAgent",
    "EdgeWALStore",
    "LocalAdapterTarget",
    "SpiffeCertPair",
    "StaleFencingTokenError",
    "build_mtls_client_ssl_context",
    "extract_spiffe_san_uris",
    "generate_test_spiffe_pki",
]
