from __future__ import annotations

import pytest

from app.protocol.command import CommandError, build_command_frame, build_ping_frame, parse_ack_payload
from app.protocol.constants import ECU_CRC_SIZE, ECU_HEADER_SIZE, MSG_COMMAND
from app.protocol.crc import crc16_ccitt
from app.protocol.frame import parse_frame


def test_crc16_vector() -> None:
    assert crc16_ccitt(b"123456789") == 0x29B1


def test_build_ping_frame_structure() -> None:
    frame = build_ping_frame(seq=0x1234, dst=1)
    header, payload = parse_frame(frame)

    assert header.msg_type == MSG_COMMAND
    assert header.seq == 0x1234
    assert header.dst == 1
    assert header.payload_len == 4
    assert len(frame) == ECU_HEADER_SIZE + 4 + ECU_CRC_SIZE

    command_id, param_len = payload[0] | (payload[1] << 8), payload[2] | (payload[3] << 8)
    assert command_id == 7
    assert param_len == 0


def test_parse_ack_payload() -> None:
    ack_seq, status = parse_ack_payload(b"\x34\x12\x00\x00")
    assert ack_seq == 0x1234
    assert status == 0


def test_build_command_frame_rejects_unknown_command_id() -> None:
    with pytest.raises(CommandError):
        build_command_frame(seq=1, dst=1, command_id=9, params=b"")
