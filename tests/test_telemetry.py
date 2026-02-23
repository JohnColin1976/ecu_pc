from __future__ import annotations

import struct

import pytest

from app.protocol.telemetry import TelemetryError, parse_telemetry_v1, telemetry_signal_value


def test_parse_telemetry_v1_ok() -> None:
    payload = struct.pack(
        "<IHHffff",
        12345,
        0x0003,
        2,
        24.5,
        3.2,
        41.25,
        1500.0,
    )
    tm = parse_telemetry_v1(payload)
    assert tm.uptime_ms == 12345
    assert tm.status_flags == 0x0003
    assert tm.error_code == 2
    assert tm.rpm == pytest.approx(1500.0)


def test_telemetry_signal_value_formats() -> None:
    payload = struct.pack("<IHHffff", 10, 0x00A5, 1, 12.0, 1.5, 30.0, 999.5)
    tm = parse_telemetry_v1(payload)
    assert telemetry_signal_value(tm, "status_flags") == "0x00A5"
    assert telemetry_signal_value(tm, "rpm") == "999.50"


def test_parse_telemetry_v1_short_payload() -> None:
    with pytest.raises(TelemetryError):
        parse_telemetry_v1(b"\x00\x01")
