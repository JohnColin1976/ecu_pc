from __future__ import annotations

import struct

from app.protocol.constants import (
    COMMAND_PING,
    F_ACK_REQUIRED,
    MSG_COMMAND,
    MSG_ACK,
    NODE_PC,
)
from app.protocol.frame import EcuHeader, build_frame


class CommandError(ValueError):
    pass


def build_command_frame(seq: int, dst: int, command_id: int, params: bytes = b"") -> bytes:
    if command_id < 1 or command_id > 8:
        raise CommandError(f"unsupported command_id: {command_id}")

    payload = build_command_payload(command_id, params)
    header = EcuHeader(
        magic=0xEC10,
        version=1,
        msg_type=MSG_COMMAND,
        src=NODE_PC,
        dst=dst,
        seq=seq,
        flags=F_ACK_REQUIRED,
        payload_len=len(payload),
    )
    return build_frame(header, payload)


def build_command_payload(command_id: int, params: bytes = b"") -> bytes:
    if len(params) > 1020:
        raise CommandError("params are too large")
    return struct.pack("<HH", command_id, len(params)) + params


def build_ping_frame(seq: int, dst: int) -> bytes:
    return build_command_frame(seq=seq, dst=dst, command_id=COMMAND_PING, params=b"")


def parse_ack_payload(payload: bytes) -> tuple[int, int]:
    if len(payload) < 4:
        raise CommandError("ACK payload too short")
    return struct.unpack("<HH", payload[:4])


def is_ack_for_seq(msg_type: int, payload: bytes, seq: int) -> bool:
    if msg_type != MSG_ACK:
        return False
    ack_seq, _ = parse_ack_payload(payload)
    return ack_seq == seq
