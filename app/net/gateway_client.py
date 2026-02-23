from __future__ import annotations

import socket
import struct
import threading
import time
from typing import Callable

from app.protocol.command import is_ack_for_seq
from app.protocol.constants import ACK_STATUS, ECU_MAX_FRAME_SIZE, MSG_ACK, MSG_TELEMETRY, NODE_DUE1
from app.protocol.frame import EcuHeader, FrameError, parse_frame
from app.protocol.command import build_ping_frame, parse_ack_payload
from app.protocol.telemetry import parse_telemetry_v1, telemetry_signal_value


LogFn = Callable[[str], None]


class GatewayClient:
    def __init__(self, log_fn: LogFn | None = None) -> None:
        self._sock: socket.socket | None = None
        self._seq = 1
        self._lock = threading.Lock()
        self._log_fn = log_fn
        self._peer: tuple[str, int] | None = None

    def _log(self, line: str) -> None:
        if self._log_fn:
            self._log_fn(line)

    def _next_seq(self) -> int:
        seq = self._seq
        self._seq = 1 if self._seq >= 0xFFFF else self._seq + 1
        return seq

    @property
    def is_connected(self) -> bool:
        return self._sock is not None

    def connect(self, host: str, port: int, timeout: float = 2.0) -> None:
        with self._lock:
            if self._sock is not None:
                return
            sock = socket.create_connection((host, port), timeout=timeout)
            sock.settimeout(timeout)
            self._sock = sock
            self._peer = (host, port)
            self._log(f"NET connected to {host}:{port}")

    def disconnect(self) -> None:
        with self._lock:
            if self._sock is None:
                return
            try:
                self._sock.close()
            finally:
                self._sock = None
                self._peer = None
            self._log("NET disconnected")

    def _require_sock(self) -> socket.socket:
        if self._sock is None:
            raise ConnectionError("not connected")
        return self._sock

    def _recv_exact(self, n: int, timeout: float) -> bytes:
        sock = self._require_sock()
        deadline = time.monotonic() + timeout
        chunks = bytearray()
        while len(chunks) < n:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("receive timeout")
            sock.settimeout(left)
            chunk = sock.recv(n - len(chunks))
            if not chunk:
                raise ConnectionError("socket closed by peer")
            chunks.extend(chunk)
        return bytes(chunks)

    def send_frame(self, frame: bytes, timeout: float = 1.0) -> None:
        if len(frame) == 0 or len(frame) > ECU_MAX_FRAME_SIZE:
            raise ValueError(f"invalid frame length: {len(frame)}")

        parse_frame(frame)
        sock = self._require_sock()
        sock.settimeout(timeout)
        sock.sendall(struct.pack("<I", len(frame)) + frame)
        self._log(f"TX len={len(frame)} hex={frame.hex(' ')}")

    def recv_frame(self, timeout: float = 1.0) -> tuple[EcuHeader, bytes]:
        hdr = self._recv_exact(4, timeout)
        frame_len = struct.unpack("<I", hdr)[0]
        if frame_len == 0 or frame_len > ECU_MAX_FRAME_SIZE:
            raise FrameError(f"invalid gateway frame length: {frame_len}")

        frame = self._recv_exact(frame_len, timeout)
        self._log(f"RX len={frame_len} hex={frame.hex(' ')}")
        return parse_frame(frame)

    def request(
        self,
        frame: bytes,
        timeout: float,
        matcher: Callable[[EcuHeader, bytes], bool] | None = None,
    ) -> tuple[EcuHeader, bytes]:
        self.send_frame(frame, timeout=timeout)
        deadline = time.monotonic() + timeout

        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("request timeout")
            header, payload = self.recv_frame(timeout=left)
            if matcher is None or matcher(header, payload):
                return header, payload

            self._log(
                "RX skipped msg_type=0x%02X seq=%u len=%u"
                % (header.msg_type, header.seq, len(payload))
            )

    def ping(self, dst: int = NODE_DUE1, timeout: float = 1.5) -> tuple[bool, str]:
        seq = self._next_seq()
        request_frame = build_ping_frame(seq=seq, dst=dst)
        started = time.monotonic()

        def matcher(header: EcuHeader, payload: bytes) -> bool:
            return is_ack_for_seq(header.msg_type, payload, seq)

        header, payload = self.request(request_frame, timeout=timeout, matcher=matcher)
        rtt_ms = (time.monotonic() - started) * 1000.0
        if header.msg_type != MSG_ACK:
            return False, f"unexpected msg_type=0x{header.msg_type:02X}"

        ack_seq, status_code = parse_ack_payload(payload)
        status_text = ACK_STATUS.get(status_code, f"UNKNOWN({status_code})")
        if ack_seq != seq:
            return False, f"ACK seq mismatch: got={ack_seq} expected={seq}"
        if status_code != 0:
            return False, f"PING NACK status={status_text}"
        return True, f"PING OK seq={seq} dst={dst} rtt_ms={rtt_ms:.1f}"

    def get_status(self, dst: int = NODE_DUE1, timeout: float = 1.5) -> tuple[bool, str]:
        if not self.is_connected:
            return False, "STATUS disconnected"

        seq = self._next_seq()
        request_frame = build_ping_frame(seq=seq, dst=dst)
        started = time.monotonic()

        def matcher(header: EcuHeader, payload: bytes) -> bool:
            return is_ack_for_seq(header.msg_type, payload, seq)

        header, payload = self.request(request_frame, timeout=timeout, matcher=matcher)
        rtt_ms = (time.monotonic() - started) * 1000.0

        if header.msg_type != MSG_ACK:
            return False, f"STATUS unexpected msg_type=0x{header.msg_type:02X}"

        ack_seq, status_code = parse_ack_payload(payload)
        status_text = ACK_STATUS.get(status_code, f"UNKNOWN({status_code})")
        if ack_seq != seq:
            return False, f"STATUS ack seq mismatch: got={ack_seq} expected={seq}"

        peer = self._peer
        peer_text = f"{peer[0]}:{peer[1]}" if peer else "n/a"
        if status_code != 0:
            return (
                False,
                f"STATUS connected peer={peer_text} dst={dst} seq={seq} ack={status_text} rtt_ms={rtt_ms:.1f}",
            )

        return (
            True,
            f"STATUS connected peer={peer_text} dst={dst} seq={seq} ack={status_text} rtt_ms={rtt_ms:.1f}",
        )

    def read_signal(
        self, signal_name: str, dst: int = NODE_DUE1, timeout: float = 2.0
    ) -> tuple[bool, str]:
        if not self.is_connected:
            return False, "READ_SIGNAL disconnected"

        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                return False, f"READ_SIGNAL timeout signal={signal_name} src={dst}"

            header, payload = self.recv_frame(timeout=left)
            if header.msg_type != MSG_TELEMETRY:
                self._log(
                    "RX skipped msg_type=0x%02X seq=%u len=%u"
                    % (header.msg_type, header.seq, len(payload))
                )
                continue
            if header.src != dst:
                self._log(
                    "RX telemetry skipped src=%u expected_src=%u"
                    % (header.src, dst)
                )
                continue

            telemetry = parse_telemetry_v1(payload)
            value = telemetry_signal_value(telemetry, signal_name)
            return (
                True,
                f"READ_SIGNAL src={dst} signal={signal_name} value={value}",
            )
