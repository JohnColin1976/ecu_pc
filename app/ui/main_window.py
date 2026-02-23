from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core.gateway_worker import GatewayWorker


class WorkerBridge(QObject):
    connect_requested = Signal(str, int)
    disconnect_requested = Signal()
    ping_requested = Signal(int, float)
    status_requested = Signal(int, float)
    read_signal_requested = Signal(str, int, float)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ECU PC Gateway Tool (patch-1)")

        self._thread = QThread(self)
        self._worker = GatewayWorker()
        self._bridge = WorkerBridge()

        self._worker.moveToThread(self._thread)
        self._bridge.connect_requested.connect(self._worker.connect_to_gateway)
        self._bridge.disconnect_requested.connect(self._worker.disconnect_from_gateway)
        self._bridge.ping_requested.connect(self._worker.send_ping)
        self._bridge.status_requested.connect(self._worker.fetch_status)
        self._bridge.read_signal_requested.connect(self._worker.read_signal)

        self._worker.status_changed.connect(self._on_status)
        self._worker.log_line.connect(self._on_log)
        self._worker.connected_changed.connect(self._on_connected_changed)
        self._worker.ping_result.connect(self._on_ping_result)
        self._worker.status_result.connect(self._on_status_result)
        self._worker.read_signal_result.connect(self._on_read_signal_result)

        self._thread.start()

        self.host_edit = QLineEdit("127.0.0.1")
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(9100)

        self.dst_spin = QSpinBox()
        self.dst_spin.setRange(1, 3)
        self.dst_spin.setValue(1)

        self.timeout_spin = QDoubleSpinBox()
        self.timeout_spin.setRange(0.1, 10.0)
        self.timeout_spin.setSingleStep(0.1)
        self.timeout_spin.setValue(1.5)
        self.signal_combo = QComboBox()
        self.signal_combo.addItems(
            [
                "rpm",
                "voltage",
                "current",
                "temperature",
                "uptime_ms",
                "status_flags",
                "error_code",
            ]
        )

        self.connect_btn = QPushButton("Connect")
        self.disconnect_btn = QPushButton("Disconnect")
        self.disconnect_btn.setEnabled(False)
        self.ping_btn = QPushButton("PING")
        self.status_btn = QPushButton("Get Status")
        self.read_signal_btn = QPushButton("Read Signal")
        self.ping_btn.setEnabled(False)
        self.status_btn.setEnabled(False)
        self.read_signal_btn.setEnabled(False)

        self.status_label = QLabel("Disconnected")
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)

        self.connect_btn.clicked.connect(self._request_connect)
        self.disconnect_btn.clicked.connect(self._request_disconnect)
        self.ping_btn.clicked.connect(self._request_ping)
        self.status_btn.clicked.connect(self._request_status)
        self.read_signal_btn.clicked.connect(self._request_read_signal)

        self.setCentralWidget(self._build_ui())

    def _build_ui(self) -> QWidget:
        root = QWidget(self)
        layout = QVBoxLayout(root)

        conn_group = QGroupBox("Connection")
        conn_grid = QGridLayout(conn_group)
        conn_grid.addWidget(QLabel("Host"), 0, 0)
        conn_grid.addWidget(self.host_edit, 0, 1)
        conn_grid.addWidget(QLabel("Port"), 0, 2)
        conn_grid.addWidget(self.port_spin, 0, 3)
        conn_grid.addWidget(self.connect_btn, 0, 4)
        conn_grid.addWidget(self.disconnect_btn, 0, 5)
        conn_grid.addWidget(QLabel("Status"), 1, 0)
        conn_grid.addWidget(self.status_label, 1, 1, 1, 5)

        diag_group = QGroupBox("Diagnostics")
        diag_row = QHBoxLayout(diag_group)
        diag_row.addWidget(QLabel("Target Node"))
        diag_row.addWidget(self.dst_spin)
        diag_row.addWidget(QLabel("Timeout (s)"))
        diag_row.addWidget(self.timeout_spin)
        diag_row.addWidget(QLabel("Signal"))
        diag_row.addWidget(self.signal_combo)
        diag_row.addWidget(self.ping_btn)
        diag_row.addWidget(self.status_btn)
        diag_row.addWidget(self.read_signal_btn)

        log_group = QGroupBox("Exchange Log")
        log_layout = QVBoxLayout(log_group)
        log_layout.addWidget(self.log_view)

        layout.addWidget(conn_group)
        layout.addWidget(diag_group)
        layout.addWidget(log_group)
        return root

    def _request_connect(self) -> None:
        host = self.host_edit.text().strip()
        port = int(self.port_spin.value())
        if not host:
            self._on_status("Host is empty")
            return
        self._bridge.connect_requested.emit(host, port)

    def _request_disconnect(self) -> None:
        self._bridge.disconnect_requested.emit()

    def _request_ping(self) -> None:
        self._bridge.ping_requested.emit(
            int(self.dst_spin.value()),
            float(self.timeout_spin.value()),
        )

    def _request_status(self) -> None:
        self._bridge.status_requested.emit(
            int(self.dst_spin.value()),
            float(self.timeout_spin.value()),
        )

    def _request_read_signal(self) -> None:
        self._bridge.read_signal_requested.emit(
            self.signal_combo.currentText(),
            int(self.dst_spin.value()),
            float(self.timeout_spin.value()),
        )

    def _timestamp(self) -> str:
        return datetime.now().strftime("%H:%M:%S.%f")[:-3]

    def _on_log(self, line: str) -> None:
        self.log_view.appendPlainText(f"[{self._timestamp()}] {line}")

    def _on_status(self, text: str) -> None:
        self.status_label.setText(text)
        self._on_log(f"STATUS {text}")

    def _on_connected_changed(self, connected: bool) -> None:
        self.connect_btn.setEnabled(not connected)
        self.disconnect_btn.setEnabled(connected)
        self.ping_btn.setEnabled(connected)
        self.status_btn.setEnabled(connected)
        self.read_signal_btn.setEnabled(connected)

    def _on_ping_result(self, ok: bool, message: str) -> None:
        prefix = "OK" if ok else "ERROR"
        self._on_log(f"PING {prefix}: {message}")

    def _on_status_result(self, ok: bool, message: str) -> None:
        prefix = "OK" if ok else "ERROR"
        self._on_log(f"GET_STATUS {prefix}: {message}")

    def _on_read_signal_result(self, ok: bool, message: str) -> None:
        prefix = "OK" if ok else "ERROR"
        self._on_log(f"READ_SIGNAL {prefix}: {message}")

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._bridge.disconnect_requested.emit()
        self._thread.quit()
        self._thread.wait(1500)
        super().closeEvent(event)
