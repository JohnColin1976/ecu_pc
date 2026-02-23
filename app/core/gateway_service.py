from __future__ import annotations

from app.net.gateway_client import GatewayClient


class GatewayService:
    def __init__(self, log_fn=None) -> None:
        self._client = GatewayClient(log_fn=log_fn)

    @property
    def is_connected(self) -> bool:
        return self._client.is_connected

    def connect(self, host: str, port: int) -> None:
        self._client.connect(host, port)

    def disconnect(self) -> None:
        self._client.disconnect()

    def ping(self, dst: int, timeout: float = 1.5) -> tuple[bool, str]:
        return self._client.ping(dst=dst, timeout=timeout)

    def get_status(self, dst: int, timeout: float = 1.5) -> tuple[bool, str]:
        return self._client.get_status(dst=dst, timeout=timeout)

    def read_signal(
        self, signal_name: str, dst: int, timeout: float = 2.0
    ) -> tuple[bool, str]:
        return self._client.read_signal(signal_name=signal_name, dst=dst, timeout=timeout)
