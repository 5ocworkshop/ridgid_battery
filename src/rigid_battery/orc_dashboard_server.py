# <FILE>src/rigid_battery/orc_dashboard_server.py</FILE> - <DESC>Local stdlib HTTP server for the read-only RIDGID battery web dashboard.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Web dashboard slice.</WCTX>
# <CLOG>Created ThreadingHTTPServer serving HTML dashboard and read-only /api/batteries, /api/scan, /api/read routes.</CLOG>
import json
import logging
from collections.abc import Callable
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from rigid_battery.col_address import normalize_address
from rigid_battery.col_snapshot_json import snapshot_document
from rigid_battery.errors import DeviceNotFoundError, RigidBatteryError
from rigid_battery.fnc_load_snapshots import load_all_snapshots
from rigid_battery.fnc_summarize_scan import ScannedDevice
from rigid_battery.ui_render_dashboard import render_dashboard

log = logging.getLogger(__name__)


def create_dashboard_server(
    host: str,
    port: int,
    *,
    data_dir: Path,
    scan_fn: Callable[[int], list[ScannedDevice]],
    read_fn: Callable[[str], Path],
) -> ThreadingHTTPServer:
    """Build a read-only local HTTP server serving the battery dashboard and JSON API."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            log.debug("http: " + format, *args)

        def _send_bytes(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
            body = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
            self._send_bytes(status, "application/json; charset=utf-8", body)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("JSON body must be an object")
            return parsed

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path in {"/", "/index.html"}:
                qs = parse_qs(parsed.query)
                selected = qs.get("address", [None])[0]
                batteries = load_all_snapshots(data_dir)
                html = render_dashboard(batteries, selected=selected, live_api=True)
                self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", html.encode("utf-8"))
                return
            if parsed.path == "/api/batteries":
                batteries = load_all_snapshots(data_dir)
                items = [
                    {
                        "address": addr,
                        "snapshot_count": len(snaps),
                        "latest": snapshot_document(
                            snaps[-1].snapshot, snaps[-1].fields, snaps[-1].captured
                        ),
                    }
                    for addr, snaps in batteries.items()
                ]
                self._send_json(HTTPStatus.OK, {"batteries": items})
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown route: {parsed.path}"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            try:
                body = self._read_json_body()
                if parsed.path == "/api/scan":
                    seconds = max(1, min(60, int(body.get("seconds", 10))))
                    devices = scan_fn(seconds)
                    self._send_json(
                        HTTPStatus.OK,
                        {"seconds": seconds, "devices": [asdict(d) for d in devices]},
                    )
                    return
                if parsed.path == "/api/read":
                    addr = normalize_address(str(body.get("address", "")))
                    saved = read_fn(addr)
                    self._send_json(HTTPStatus.OK, {"address": addr, "saved": str(saved)})
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown route: {parsed.path}"})
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except DeviceNotFoundError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            except RigidBatteryError as exc:
                self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)})

    return ThreadingHTTPServer((host, port), Handler)


# <FILE>src/rigid_battery/orc_dashboard_server.py</FILE> - <DESC>Local stdlib HTTP server for the read-only RIDGID battery web dashboard.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
