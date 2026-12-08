"""Fleet interoperability adapters (VDA 5050 v3.0.0, ISO 21423:2026, Open-RMF)."""

from __future__ import annotations

from robotops_fleet.interop import (
    INTEROP_SAFETY_DISCLAIMER,
    FleetProtocolDescriptor,
    ISO21423InteropAdapter,
    OpenRMFInteropAdapter,
    VDA5050v3InteropAdapter,
    get_fleet_protocol_descriptor,
)

__all__ = [
    "INTEROP_SAFETY_DISCLAIMER",
    "FleetProtocolDescriptor",
    "ISO21423InteropAdapter",
    "OpenRMFInteropAdapter",
    "VDA5050v3InteropAdapter",
    "get_fleet_protocol_descriptor",
]
