from __future__ import annotations

from PySide6.QtCore import QObject, Signal, Slot

from app.core.gateway_service import GatewayService


class GatewayWorker(QObject):
    status_changed = Signal(str)
    log_line = Signal(str)
    connected_changed = Signal(bool)
    ping_result = Signal(bool, str)
    status_result = Signal(bool, str)
    read_signal_result = Signal(bool, str)

    def __init__(self) -> None:
        super().__init__()
        self._service = GatewayService(log_fn=self.log_line.emit)

    @Slot(str, int)
    def connect_to_gateway(self, host: str, port: int) -> None:
        try:
            self._service.connect(host, port)
            self.status_changed.emit(f"Connected to {host}:{port}")
            self.connected_changed.emit(True)
        except Exception as exc:
            self.status_changed.emit(f"Connect error: {exc}")
            self.connected_changed.emit(False)

    @Slot()
    def disconnect_from_gateway(self) -> None:
        try:
            self._service.disconnect()
        finally:
            self.status_changed.emit("Disconnected")
            self.connected_changed.emit(False)

    @Slot(int, float)
    def send_ping(self, dst: int, timeout: float) -> None:
        if not self._service.is_connected:
            self.ping_result.emit(False, "Not connected")
            return

        try:
            ok, message = self._service.ping(dst=dst, timeout=timeout)
            self.ping_result.emit(ok, message)
        except Exception as exc:
            self.ping_result.emit(False, f"PING error: {exc}")

    @Slot(int, float)
    def fetch_status(self, dst: int, timeout: float) -> None:
        if not self._service.is_connected:
            self.status_result.emit(False, "Not connected")
            return

        try:
            ok, message = self._service.get_status(dst=dst, timeout=timeout)
            self.status_result.emit(ok, message)
        except Exception as exc:
            self.status_result.emit(False, f"STATUS error: {exc}")

    @Slot(str, int, float)
    def read_signal(self, signal_name: str, dst: int, timeout: float) -> None:
        if not self._service.is_connected:
            self.read_signal_result.emit(False, "Not connected")
            return

        try:
            ok, message = self._service.read_signal(
                signal_name=signal_name,
                dst=dst,
                timeout=timeout,
            )
            self.read_signal_result.emit(ok, message)
        except Exception as exc:
            self.read_signal_result.emit(False, f"READ_SIGNAL error: {exc}")
