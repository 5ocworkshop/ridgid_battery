# <FILE>src/rigid_battery/orc_cli.py</FILE> - <DESC>rigid-battery CLI: argument parsing, command orchestration, exit codes.</DESC>
# <VERS>VERSION: 0.3.0</VERS>
# <WCTX>Web dashboard slice (static HTML export and local stdlib HTTP server).</WCTX>
# <CLOG>Added `dashboard` CLI subcommand supporting static HTML export and --serve local HTTP server.</CLOG>
"""rigid-battery: read telemetry from RIDGID OCTANE Bluetooth batteries.

Bluetooth access goes through a small Windows helper (build/rigid-ble-bridge.exe) that is
compiled from helper/*.cs with the C# compiler built into Windows; nothing is installed on
Windows. The helper is read-only: it never writes to a battery.
"""

import argparse
import json
import logging
import os
import sys
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from rigid_battery.cls_bridge_runner import BridgeRunner
from rigid_battery.col_address import normalize_address
from rigid_battery.col_snapshot_json import snapshot_document
from rigid_battery.errors import RigidBatteryError
from rigid_battery.fnc_build_helper import build_helper, default_build_config
from rigid_battery.fnc_decode_snapshot import decode_snapshot
from rigid_battery.fnc_load_snapshots import load_all_snapshots
from rigid_battery.fnc_save_snapshot import save_snapshot
from rigid_battery.fnc_summarize_scan import ScannedDevice, summarize_scan
from rigid_battery.orc_dashboard_server import create_dashboard_server
from rigid_battery.orc_logging_setup import setup_logging
from rigid_battery.ui_render_dashboard import render_dashboard
from rigid_battery.ui_render_report import render_report
from rigid_battery.ui_render_scan import render_scan

log = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = Path(os.environ.get("RIDGID_DATA_DIR", str(REPO_ROOT / "data")))


def _int_range(lo: int, hi: int) -> Callable[[str], int]:
    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"{text!r} is not an integer") from exc
        if not lo <= value <= hi:
            raise argparse.ArgumentTypeError(f"must be between {lo} and {hi}")
        return value

    return parse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rigid-battery",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="debug logging to stderr (per-module: RIDGID_LOG=mod=LEVEL,...)",
    )
    common.add_argument(
        "--helper",
        type=Path,
        default=None,
        help="use this helper executable instead of building build/"
        "rigid-ble-bridge.exe (skips the build check)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    b = sub.add_parser(
        "build-helper", parents=[common], help="compile the Windows BLE helper (skips if unchanged)"
    )
    b.add_argument("--force", action="store_true", help="recompile even if sources are unchanged")

    s = sub.add_parser(
        "scan", parents=[common], help="listen for BLE advertisements and list RIDGID batteries"
    )
    s.add_argument(
        "--seconds", type=_int_range(1, 3600), default=15, help="how long to listen (default: 15)"
    )
    s.add_argument(
        "--all", action="store_true", help="list every BLE device heard, not only RIDGID"
    )
    s.add_argument(
        "--json", action="store_true", help="print machine-readable JSON instead of a table"
    )

    r = sub.add_parser(
        "read",
        parents=[common],
        help="connect to one battery, read every value, decode, and save a snapshot",
    )
    r.add_argument(
        "address",
        type=normalize_address,
        help="battery Bluetooth address, e.g. F8:F0:05:00:00:01 (see `scan`)",
    )
    r.add_argument(
        "--timeout-ms",
        type=_int_range(1000, 120000),
        default=15000,
        help="per-operation Bluetooth timeout (default: 15000)",
    )
    r.add_argument("--json", action="store_true", help="print the snapshot document as JSON")
    r.add_argument("--no-save", action="store_true", help="do not write a snapshot file")
    r.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help="where snapshots are saved (default: RIDGID_DATA_DIR or <repo>/data); "
        "files are <address>/<UTC stamp>-snapshot.json, never overwritten",
    )

    d = sub.add_parser(
        "dashboard",
        parents=[common],
        help="export a self-contained HTML battery dashboard or serve it locally",
    )
    d.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help="snapshot directory (default: RIDGID_DATA_DIR or <repo>/data)",
    )
    d.add_argument(
        "--out",
        type=Path,
        default=None,
        help="output HTML path when exporting static dashboard (default: <data-dir>/dashboard.html)",
    )
    d.add_argument(
        "--serve",
        action="store_true",
        help="run local read-only HTTP server with live Scan and Read buttons",
    )
    d.add_argument("--host", default="127.0.0.1", help="bind host for --serve (default: 127.0.0.1)")
    d.add_argument(
        "--port",
        type=_int_range(0, 65535),
        default=8765,
        help="bind port for --serve (default: 8765)",
    )
    return parser


def _resolve_helper(args: argparse.Namespace) -> Path:
    if args.helper is not None:
        helper: Path = args.helper
        return helper
    return build_helper(default_build_config(REPO_ROOT)).exe


def _cmd_build_helper(args: argparse.Namespace) -> int:
    result = build_helper(default_build_config(REPO_ROOT), force=args.force)
    print(f"{result.action}: {result.exe}")
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    runner = BridgeRunner(_resolve_helper(args))
    advs = runner.scan(seconds=args.seconds)
    every = summarize_scan(advs, ridgid_only=False)
    shown = every if args.all else [d for d in every if d.is_ridgid]
    if args.json:
        payload = {
            "seconds": args.seconds,
            "total_devices": len(every),
            "devices": [asdict(d) for d in shown],
        }
        print(json.dumps(payload, indent=2))
    else:
        print(
            render_scan(
                shown, total_devices=len(every), seconds=args.seconds, ridgid_only=not args.all
            )
        )
    return 0


def _cmd_read(args: argparse.Namespace) -> int:
    runner = BridgeRunner(_resolve_helper(args))
    snapshot = runner.read(args.address, timeout_ms=args.timeout_ms)
    captured = datetime.now(UTC).replace(microsecond=0)
    fields = decode_snapshot(snapshot, captured)
    if args.json:
        print(json.dumps(snapshot_document(snapshot, fields, captured), indent=2))
    else:
        print(render_report(snapshot, fields, captured))
    if not args.no_save:
        path = save_snapshot(args.data_dir, snapshot, fields, captured)
        print(f"saved snapshot: {path}", file=sys.stderr)
    return 0


def _cmd_dashboard(args: argparse.Namespace) -> int:
    if not args.serve:
        batteries = load_all_snapshots(args.data_dir)
        out: Path = args.out if args.out is not None else args.data_dir / "dashboard.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_dashboard(batteries, live_api=False), encoding="utf-8")
        print(f"wrote dashboard: {out}")
        return 0

    def scan_fn(seconds: int) -> list[ScannedDevice]:
        runner = BridgeRunner(_resolve_helper(args))
        return summarize_scan(runner.scan(seconds=seconds), ridgid_only=True)

    def read_fn(address: str) -> Path:
        runner = BridgeRunner(_resolve_helper(args))
        snapshot = runner.read(address)
        captured = datetime.now(UTC).replace(microsecond=0)
        fields = decode_snapshot(snapshot, captured)
        return save_snapshot(args.data_dir, snapshot, fields, captured)

    server = create_dashboard_server(
        args.host, args.port, data_dir=args.data_dir, scan_fn=scan_fn, read_fn=read_fn
    )
    host_raw, port = server.server_address[:2]
    host = host_raw.decode() if isinstance(host_raw, bytes) else host_raw
    print(f"serving dashboard at http://{host}:{port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


_COMMANDS: dict[str, Callable[[argparse.Namespace], int]] = {
    "build-helper": _cmd_build_helper,
    "scan": _cmd_scan,
    "read": _cmd_read,
    "dashboard": _cmd_dashboard,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(verbose=args.verbose)
    try:
        return _COMMANDS[args.command](args)
    except RigidBatteryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    except Exception:
        log.exception("unexpected failure in command %r", args.command)
        return 1


if __name__ == "__main__":
    sys.exit(main())

# <FILE>src/rigid_battery/orc_cli.py</FILE> - <DESC>rigid-battery CLI: argument parsing, command orchestration, exit codes.</DESC>
# <VERS>END OF VERSION: 0.3.0</VERS>
