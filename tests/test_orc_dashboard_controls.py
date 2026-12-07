# <FILE>tests/test_orc_dashboard_controls.py</FILE> - <DESC>Tests for dashboard server control APIs and dangerous-write 403 safety gate.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>GATT write/control slice with strict lock/passkey safety guards on the local web server.</WCTX>
# <CLOG>Added tests verifying safe control routes work and lock/passkey routes return 403 unless allow_dangerous_writes and confirm=true are set.</CLOG>
import json
import threading
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ridgid_battery.fnc_send_command import CommandOutcome
from ridgid_battery.orc_dashboard_server import create_dashboard_server


def _post(url: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    req = Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_dashboard_safe_controls_and_dangerous_write_gate(tmp_path: Path) -> None:
    calls: list[tuple[str, bytes]] = []

    def fake_send(address: str, payload: bytes, **kwargs: Any) -> CommandOutcome:
        calls.append((address, payload))
        return CommandOutcome(
            command=f"CMD (0x{payload[0]:02x})",
            status="SUCCESS",
            ok=True,
            response_hex=f"{payload[0]:02x}0000",
            notifications=(),
        )

    server = create_dashboard_server(
        "127.0.0.1",
        0,
        data_dir=tmp_path,
        scan_fn=lambda _s: [],
        read_fn=lambda _a: tmp_path / "x.json",
        send_fn=fake_send,
        allow_dangerous_writes=False,
    )
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        st, data = _post(f"{base}/api/locate", {"address": "f8:f0:05:00:00:01", "mode": "visual"})
        assert st == 200
        assert data["ok"] is True
        assert calls[-1] == ("F8F005000001", bytes([0x05]) + bytes(8) + bytes([0x02]))

        st2, _ = _post(f"{base}/api/rename", {"address": "F8F005000001", "name": "Pack 1"})
        assert st2 == 200
        assert calls[-1][1][0] == 0x02

        st3, _ = _post(f"{base}/api/sync-rtc", {"address": "F8F005000001", "epoch": 1796678400})
        assert st3 == 200
        assert calls[-1][1][0] == 0x06

        st4, _ = _post(
            f"{base}/api/alerts",
            {"address": "F8F005000001", "alerts": ["BELOW_10_PERCENT"]},
        )
        assert st4 == 200
        assert calls[-1][1] == bytes([0x04]) + bytes(8) + bytes([0x01])

        st5, _ = _post(f"{base}/api/check-passkey", {"address": "F8F005000001"})
        assert st5 == 200
        assert calls[-1][1] == bytes([0x08]) + bytes(8)

        # Dangerous routes MUST return 403 by default even with confirm=True
        st_lock, err_lock = _post(
            f"{base}/api/lock", {"address": "F8F005000001", "mode": "manual", "confirm": True}
        )
        assert st_lock == 403
        assert "dangerous" in err_lock["error"].lower()

        st_pk, _ = _post(
            f"{base}/api/passkey",
            {
                "address": "F8F005000001",
                "action": "set",
                "new_passkey": "12345678",
                "confirm": True,
            },
        )
        assert st_pk == 403
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_dangerous_writes_still_require_confirm_true(tmp_path: Path) -> None:
    calls: list[bytes] = []

    def fake_send(_addr: str, payload: bytes, **kwargs: Any) -> CommandOutcome:
        calls.append(payload)
        return CommandOutcome("USER_LOCKOUT (0x03)", "SUCCESS", True, "030000", ())

    server = create_dashboard_server(
        "127.0.0.1",
        0,
        data_dir=tmp_path,
        scan_fn=lambda _s: [],
        read_fn=lambda _a: tmp_path / "x.json",
        send_fn=fake_send,
        allow_dangerous_writes=True,
    )
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        st_no, _ = _post(f"{base}/api/lock", {"address": "F8F005000001", "mode": "manual"})
        assert st_no == 400
        assert calls == []

        st_yes, _ = _post(
            f"{base}/api/lock", {"address": "F8F005000001", "mode": "manual", "confirm": True}
        )
        assert st_yes == 200
        assert calls == [bytes([0x03]) + bytes(8) + bytes([0x01, 0x01])]
    finally:
        server.shutdown()
        server.server_close()


# <FILE>tests/test_orc_dashboard_controls.py</FILE> - <DESC>Tests for dashboard server control APIs and dangerous-write 403 safety gate.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
