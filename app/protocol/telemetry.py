from __future__ import annotations

import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class TelemetryV1:
    uptime_ms: int
    status_flags: int
    error_code: int
    voltage: float
    current: float
    temperature: float
    rpm: float


class TelemetryError(ValueError):
    pass


_TELEMETRY_V1_FORMAT = "<IHHffff"
_TELEMETRY_V1_SIZE = struct.calcsize(_TELEMETRY_V1_FORMAT)


def parse_telemetry_v1(payload: bytes) -> TelemetryV1:
    if len(payload) < _TELEMETRY_V1_SIZE:
        raise TelemetryError(
            f"telemetry payload too short: {len(payload)} < {_TELEMETRY_V1_SIZE}"
        )

    fields = struct.unpack(_TELEMETRY_V1_FORMAT, payload[:_TELEMETRY_V1_SIZE])
    return TelemetryV1(*fields)


def telemetry_signal_value(msg: TelemetryV1, signal_name: str) -> str:
    key = signal_name.strip().lower()
    if key == "uptime_ms":
        return str(msg.uptime_ms)
    if key == "status_flags":
        return f"0x{msg.status_flags:04X}"
    if key == "error_code":
        return str(msg.error_code)
    if key == "voltage":
        return f"{msg.voltage:.3f} V"
    if key == "current":
        return f"{msg.current:.3f} A"
    if key == "temperature":
        return f"{msg.temperature:.3f} C"
    if key == "rpm":
        return f"{msg.rpm:.2f}"
    raise TelemetryError(f"unsupported signal: {signal_name}")
