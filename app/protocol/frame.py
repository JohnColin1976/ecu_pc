from __future__ import annotations

from dataclasses import dataclass
import struct

from app.protocol.constants import (
    ECU_CRC_SIZE,
    ECU_HEADER_FORMAT,
    ECU_HEADER_SIZE,
    ECU_MAGIC,
    ECU_MAX_FRAME_SIZE,
    ECU_MAX_PAYLOAD,
    ECU_VERSION,
)
from app.protocol.crc import crc16_ccitt


@dataclass(frozen=True)
class EcuHeader:
    magic: int
    version: int
    msg_type: int
    src: int
    dst: int
    seq: int
    flags: int
    payload_len: int
    reserved1: int = 0
    reserved2: int = 0


class FrameError(ValueError):
    pass


def pack_header(header: EcuHeader) -> bytes:
    return struct.pack(
        ECU_HEADER_FORMAT,
        header.magic,
        header.version,
        header.msg_type,
        header.src,
        header.dst,
        header.seq,
        header.flags,
        header.payload_len,
        header.reserved1,
        header.reserved2,
    )


def unpack_header(raw: bytes) -> EcuHeader:
    if len(raw) != ECU_HEADER_SIZE:
        raise FrameError(f"invalid header size: {len(raw)}")
    fields = struct.unpack(ECU_HEADER_FORMAT, raw)
    return EcuHeader(*fields)


def build_frame(header: EcuHeader, payload: bytes = b"") -> bytes:
    if len(payload) > ECU_MAX_PAYLOAD:
        raise FrameError(f"payload too large: {len(payload)}")
    if header.payload_len != len(payload):
        raise FrameError("header payload_len does not match payload size")

    header_bytes = pack_header(header)
    crc = crc16_ccitt(header_bytes + payload)
    return header_bytes + payload + struct.pack("<H", crc)


def parse_frame(frame: bytes) -> tuple[EcuHeader, bytes]:
    if len(frame) < ECU_HEADER_SIZE + ECU_CRC_SIZE:
        raise FrameError("frame too short")
    if len(frame) > ECU_MAX_FRAME_SIZE:
        raise FrameError(f"frame too large: {len(frame)}")

    header = unpack_header(frame[:ECU_HEADER_SIZE])
    if header.magic != ECU_MAGIC:
        raise FrameError(f"bad magic: 0x{header.magic:04X}")
    if header.version != ECU_VERSION:
        raise FrameError(f"unsupported version: {header.version}")
    if header.payload_len > ECU_MAX_PAYLOAD:
        raise FrameError(f"payload_len too large: {header.payload_len}")

    expected_len = ECU_HEADER_SIZE + header.payload_len + ECU_CRC_SIZE
    if len(frame) != expected_len:
        raise FrameError(
            f"bad frame length: got={len(frame)} expected={expected_len}"
        )

    payload = frame[ECU_HEADER_SIZE : ECU_HEADER_SIZE + header.payload_len]
    rx_crc = struct.unpack("<H", frame[-ECU_CRC_SIZE:])[0]
    calc_crc = crc16_ccitt(frame[:-ECU_CRC_SIZE])
    if rx_crc != calc_crc:
        raise FrameError(f"bad crc: got=0x{rx_crc:04X} expected=0x{calc_crc:04X}")

    return header, payload
