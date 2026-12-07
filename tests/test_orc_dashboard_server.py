# <FILE>tests/test_orc_dashboard_server.py</FILE> - <DESC>Tests for the local stdlib HTTP dashboard server and JSON API endpoints.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Web dashboard slice.</WCTX>
# <CLOG>Created HTTP endpoint tests for HTML index, /api/batteries, /api/scan, and /api/read using fake BLE callbacks.</CLOG>
import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from ridgid_battery.errors import DeviceNotFoundError
from ridgid_battery.fnc_decode_snapshot import decode_snapshot
from ridgid_battery.fnc_save_snapshot import save_snapshot
from ridgid_battery.fnc_summarize_scan import ScannedDevice
from ridgid_battery.orc_dashboard_server import create_dashboard_server
from tests.fakes import fixture_snapshot

CAPTURED = datetime(2026, 12, 7, 19, 7, 0, tzinfo=UTC)


def _request(url: str, payload: dict[str, Any] | None = None) -> tuple[int, str, str]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    with urlopen(req, timeout=5) as resp:
        return resp.status, resp.headers.get_content_type(), resp.read().decode("utf-8")


def test_dashboard_server_routes(tmp_path: Path) -> None:
    snap = fixture_snapshot()
    saved = save_snapshot(tmp_path, snap, decode_snapshot(snap, CAPTURED), CAPTURED)
    seen_reads: list[str] = []

    def fake_scan(seconds: int) -> list[ScannedDevice]:
        assert seconds == 5
        return [
            ScannedDevice(
                address="F8F005000001",
                name="RIDGID Battery",
                best_rssi=-62,
                last_rssi=-62,
                count=2,
                first_seen="2026-12-07T19:07:00Z",
                last_seen="2026-12-07T19:07:01Z",
                adv_types=("ConnectableUndirected",),
                service_uuids=(),
                is_ridgid=True,
            )
        ]

    def fake_read(address: str) -> Path:
        seen_reads.append(address)
        if address == "AABBCCDDEEFF":
            raise DeviceNotFoundError("not in range")
        return saved

    server = create_dashboard_server(
        "127.0.0.1", 0, data_dir=tmp_path, scan_fn=fake_scan, read_fn=fake_read
    )
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        status, ctype, html = _request(f"{base}/")
        assert status == 200
        assert ctype == "text/html"
        assert "R8400806" in html
        assert 'id="btn-scan"' in html

        status, ctype, body = _request(f"{base}/api/batteries")
        assert status == 200
        assert ctype == "application/json"
        data = json.loads(body)
        assert len(data["batteries"]) == 1
        assert data["batteries"][0]["address"] == "F8F005000001"

        status, _, body = _request(f"{base}/api/scan", {"seconds": 5})
        assert status == 200
        assert json.loads(body)["devices"][0]["address"] == "F8F005000001"

        status, _, body = _request(f"{base}/api/read", {"address": "f8:f0:05:00:00:01"})
        assert status == 200
        assert seen_reads == ["F8F005000001"]
        assert json.loads(body)["address"] == "F8F005000001"

        with pytest.raises(HTTPError) as exc:
            _request(f"{base}/api/read", {"address": "AA:BB:CC:DD:EE:FF"})
        assert exc.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


# <FILE>tests/test_orc_dashboard_server.py</FILE> - <DESC>Tests for the local stdlib HTTP dashboard server and JSON API endpoints.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
