# ecu_pc (patch-1)

Minimal PySide6 GUI for Ethernet communication with `ecu_gw_t113` over `protocol_v1_0`.

Current patch includes:
- Connect/Disconnect to gateway.
- `PING` command to selected target node.
- `Get Status` action (status snapshot via `PING+ACK`, with RTT/peer info in log).
- `Read Signal` action (reads selected field from incoming `TELEMETRY` frame of target node).
- TX/RX exchange log with timestamps.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

Default gateway port: `9100`.
