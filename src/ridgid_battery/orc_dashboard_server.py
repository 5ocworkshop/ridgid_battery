# <FILE>src/ridgid_battery/orc_dashboard_server.py</FILE> - <DESC>Local stdlib HTTP server for the RIDGID battery dashboard and guarded control APIs.</DESC>
# <VERS>VERSION: 0.2.0</VERS>
# <WCTX>GATT write/control slice with strict lock/passkey safety guards on the local web server.</WCTX>
# <CLOG>Added safe control endpoints (locate, sync-rtc, rename, alerts, check-passkey, edr) and gated lock/passkey behind allow_dangerous_writes + confirm=true.</CLOG>
import json
import logging
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from ridgid_battery.col_address import normalize_address
from ridgid_battery.col_encode_ridgid import (
    encode_audio_alerts,
    encode_check_passkey,
    encode_delayed_lock,
    encode_locate,
    encode_manual_lock,
    encode_proximity_lock,
    encode_rename,
    encode_scheduled_lock,
    encode_set_passkey,
    encode_sync_rtc,
    encode_unlock,
    parse_passkey,
)
from ridgid_battery.col_snapshot_json import snapshot_document
from ridgid_battery.errors import DeviceNotFoundError, RidgidBatteryError
from ridgid_battery.fnc_load_snapshots import load_all_snapshots
from ridgid_battery.fnc_send_command import CommandOutcome, EdrRecordPacket
from ridgid_battery.fnc_summarize_scan import ScannedDevice
from ridgid_battery.ui_render_dashboard import render_dashboard

log = logging.getLogger(__name__)

type SendFn = Callable[[str, bytes], CommandOutcome]
type EdrFn = Callable[[str, str, int], list[EdrRecordPacket]]


def _encode_lock_request(body: dict[str, Any], passkey: bytes) -> bytes:
    mode = str(body.get("mode", "")).strip().lower()
    if mode == "unlock":
        return encode_unlock(passkey)
    if body.get("confirm") is not True:
        raise ValueError(
            "locking a battery requires confirm=true (packs have no physical factory-reset button)"
        )
    if mode == "manual":
        return encode_manual_lock(passkey)
    if mode == "proximity":
        return encode_proximity_lock(passkey)
    if mode == "delayed":
        return encode_delayed_lock(int(body["epoch"]), passkey)
    if mode == "scheduled":
        days = body.get("days")
        if not isinstance(days, list):
            raise ValueError("scheduled lock requires 'days' list")
        return encode_scheduled_lock(
            [str(d) for d in days],
            str(body.get("lock_time", "")),
            str(body.get("unlock_time", "")),
            passkey,
            tz_offset_min=int(body.get("tz_offset_min", 0)),
        )
    raise ValueError(f"unknown lock mode: {mode!r}")


def _encode_passkey_request(body: dict[str, Any]) -> bytes:
    if body.get("confirm") is not True:
        raise ValueError(
            "changing a passkey requires confirm=true (packs have no physical factory-reset button)"
        )
    action = str(body.get("action", "")).strip().lower()
    old_pk = parse_passkey(str(body.get("old_passkey", "")))
    if action == "clear":
        return encode_set_passkey(old_pk, bytes(8))
    if action == "set":
        new_raw = str(body.get("new_passkey", ""))
        if not new_raw:
            raise ValueError("new_passkey is required for action='set'")
        return encode_set_passkey(old_pk, parse_passkey(new_raw))
    raise ValueError(f"unknown passkey action: {action!r} (expected 'set' or 'clear')")


def create_dashboard_server(
    host: str,
    port: int,
    *,
    data_dir: Path,
    scan_fn: Callable[[int], list[ScannedDevice]],
    read_fn: Callable[[str], Path],
    send_fn: SendFn | None = None,
    edr_fn: EdrFn | None = None,
    allow_dangerous_writes: bool = False,
) -> ThreadingHTTPServer:
    """Build a local HTTP server serving the battery dashboard and JSON control APIs."""

    def _require_send() -> SendFn:
        if send_fn is None:
            raise RidgidBatteryError("write commands are not configured on this server")
        return send_fn

    def _require_edr() -> EdrFn:
        if edr_fn is None:
            raise RidgidBatteryError("EDR requests are not configured on this server")
        return edr_fn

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

        def _dispatch_control(self, path: str, body: dict[str, Any]) -> bool:
            if path in {"/api/lock", "/api/passkey"} and not allow_dangerous_writes:
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {
                        "error": "dangerous lock/passkey writes are disabled; "
                        "restart server with --allow-dangerous-writes to enable"
                    },
                )
                return True
            if path == "/api/edr":
                addr = normalize_address(str(body.get("address", "")))
                kind = str(body.get("kind", "edr-priority"))
                start = int(body.get("start_record", 0))
                records = _require_edr()(addr, kind, start)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "address": addr,
                        "kind": kind,
                        "records": [
                            {
                                "ts": r.ts,
                                "raw_hex": r.raw_hex,
                                "fields": [asdict(f) for f in r.fields],
                            }
                            for r in records
                        ],
                    },
                )
                return True
            if path not in {
                "/api/locate",
                "/api/sync-rtc",
                "/api/rename",
                "/api/alerts",
                "/api/check-passkey",
                "/api/lock",
                "/api/passkey",
            }:
                return False
            addr = normalize_address(str(body.get("address", "")))
            pk = parse_passkey(str(body.get("passkey", "")))
            if path == "/api/locate":
                payload = encode_locate(str(body.get("mode", "both")), pk)
            elif path == "/api/sync-rtc":
                epoch = int(body.get("epoch", int(datetime.now(UTC).timestamp())))
                payload = encode_sync_rtc(epoch, pk)
            elif path == "/api/rename":
                payload = encode_rename(str(body.get("name", "")))
            elif path == "/api/alerts":
                raw_alerts = body.get("alerts", [])
                if not isinstance(raw_alerts, list):
                    raise ValueError("'alerts' must be a list of alert names")
                payload = encode_audio_alerts([str(a) for a in raw_alerts], pk)
            elif path == "/api/check-passkey":
                payload = encode_check_passkey()
            elif path == "/api/lock":
                payload = _encode_lock_request(body, pk)
            else:
                payload = _encode_passkey_request(body)
            outcome = _require_send()(addr, payload)
            self._send_json(HTTPStatus.OK, asdict(outcome))
            return True

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path in {"/", "/index.html"}:
                qs = parse_qs(parsed.query)
                selected = qs.get("address", [None])[0]
                batteries = load_all_snapshots(data_dir)
                html = render_dashboard(
                    batteries,
                    selected=selected,
                    live_api=True,
                    allow_dangerous_writes=allow_dangerous_writes,
                )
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
                if self._dispatch_control(parsed.path, body):
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown route: {parsed.path}"})
            except (KeyError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except DeviceNotFoundError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            except RidgidBatteryError as exc:
                self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)})

    return ThreadingHTTPServer((host, port), Handler)


# <FILE>src/ridgid_battery/orc_dashboard_server.py</FILE> - <DESC>Local stdlib HTTP server for the RIDGID battery dashboard and guarded control APIs.</DESC>
# <VERS>END OF VERSION: 0.2.0</VERS>
