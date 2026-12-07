# <FILE>src/ridgid_battery/orc_cli.py</FILE> - <DESC>ridgid-battery CLI: argument parsing, command orchestration, safety guards, exit codes.</DESC>
# <VERS>VERSION: 0.4.0</VERS>
# <WCTX>GATT write/control slice with strict lock/passkey safety guards.</WCTX>
# <CLOG>Added rename, locate, sync-rtc, alerts, check-passkey, edr, and confirmation-guarded lock and passkey subcommands plus --allow-dangerous-writes on dashboard --serve.</CLOG>
"""ridgid-battery: read and control RIDGID 18V OCTANE Bluetooth batteries.

Bluetooth access goes through a small Windows helper (build/ridgid-ble-bridge.exe) compiled from
helper/*.cs with the C# compiler built into Windows. High-risk lock and passkey commands require
explicit confirmation flags because packs have no physical factory-reset button.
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

from ridgid_battery.cls_bridge_runner import BridgeRunner
from ridgid_battery.col_address import normalize_address
from ridgid_battery.col_decode_ridgid import AUDIO_ALERT_BITS
from ridgid_battery.col_encode_ridgid import (
    EDR_KINDS,
    LOCATE_MODES,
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
from ridgid_battery.errors import RidgidBatteryError
from ridgid_battery.fnc_build_helper import build_helper, default_build_config
from ridgid_battery.fnc_decode_snapshot import decode_snapshot
from ridgid_battery.fnc_load_snapshots import load_all_snapshots
from ridgid_battery.fnc_save_snapshot import save_snapshot
from ridgid_battery.fnc_send_command import (
    CommandOutcome,
    EdrRecordPacket,
    request_edr_records,
    send_command,
)
from ridgid_battery.fnc_summarize_scan import ScannedDevice, summarize_scan
from ridgid_battery.orc_dashboard_server import create_dashboard_server
from ridgid_battery.orc_logging_setup import setup_logging
from ridgid_battery.ui_render_dashboard import render_dashboard
from ridgid_battery.ui_render_report import render_report
from ridgid_battery.ui_render_scan import render_scan

log = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = Path(os.environ.get("RIDGID_DATA_DIR", str(REPO_ROOT / "data")))

_LOCK_WARNING = (
    "REFUSED: locking a RIDGID 18V OCTANE battery disables output and packs have NO physical\n"
    "factory-reset button. If a passkey is set and lost, the pack cannot be unlocked.\n"
    "Re-run with --confirm-lock only if you are sure you want to send this command."
)
_PASSKEY_WARNING = (
    "REFUSED: setting or clearing a passkey writes persistent pack memory and packs have NO\n"
    "physical factory-reset button. Losing a passkey permanently blocks all protected commands.\n"
    "Record your passkey safely and re-run with --confirm-passkey if you want to proceed."
)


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


def _add_write_common(p: argparse.ArgumentParser, *, with_passkey: bool = True) -> None:
    p.add_argument(
        "address",
        type=normalize_address,
        help="battery Bluetooth address, e.g. F8:F0:05:00:00:01 (see `scan`)",
    )
    if with_passkey:
        p.add_argument(
            "--passkey",
            default="",
            help="8-byte passkey (8 ASCII chars or 'hex:<16 hex>'; omit if no passkey is set)",
        )
    p.add_argument(
        "--timeout-ms",
        type=_int_range(1000, 120000),
        default=15000,
        help="per-operation Bluetooth timeout (default: 15000)",
    )
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ridgid-battery",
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
        "ridgid-ble-bridge.exe (skips the build check)",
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
        help="where snapshots are saved (default: RIDGID_DATA_DIR or <repo>/data)",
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
        help="run local HTTP server with live Scan, Read, and safe battery controls",
    )
    d.add_argument("--host", default="127.0.0.1", help="bind host for --serve (default: 127.0.0.1)")
    d.add_argument(
        "--port",
        type=_int_range(0, 65535),
        default=8765,
        help="bind port for --serve (default: 8765)",
    )
    d.add_argument(
        "--allow-dangerous-writes",
        action="store_true",
        help="enable lock and passkey endpoints on --serve (OFF by default; dangerous)",
    )
    _register_write_subparsers(sub, common)
    return parser


def _register_write_subparsers(
    sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    p_ren = sub.add_parser(
        "rename", parents=[common], help="set custom battery name (<=15 UTF-8 bytes)"
    )
    _add_write_common(p_ren, with_passkey=False)
    p_ren.add_argument("name", help="new custom name (1..15 UTF-8 bytes)")

    p_loc = sub.add_parser(
        "locate", parents=[common], help="trigger or stop battery audio/LED locate"
    )
    _add_write_common(p_loc)
    p_loc.add_argument("--mode", choices=tuple(LOCATE_MODES), default="both", help="locate mode")

    p_rtc = sub.add_parser("sync-rtc", parents=[common], help="sync battery UTC clock to host time")
    _add_write_common(p_rtc)
    p_rtc.add_argument(
        "--epoch",
        type=int,
        default=None,
        help="explicit UTC Unix epoch seconds (default: current host UTC time)",
    )

    p_al = sub.add_parser("alerts", parents=[common], help="configure 7-bit pack audio alerts")
    _add_write_common(p_al)
    p_al.add_argument(
        "--enable",
        nargs="*",
        default=[],
        choices=AUDIO_ALERT_BITS,
        help="alert flags to enable (omit or pass --clear to disable all)",
    )
    p_al.add_argument("--clear", action="store_true", help="disable all audio alerts")

    p_chk = sub.add_parser(
        "check-passkey", parents=[common], help="query whether a passkey is defined on the pack"
    )
    _add_write_common(p_chk, with_passkey=False)

    p_edr = sub.add_parser(
        "edr", parents=[common], help="request EDR or amp-trace notification records from the pack"
    )
    _add_write_common(p_edr, with_passkey=False)
    p_edr.add_argument("--kind", choices=tuple(EDR_KINDS), default="edr-priority")
    p_edr.add_argument("--start", type=_int_range(0, 0xFFFFFF), default=0, help="start record #")
    p_edr.add_argument("--wait-ms", type=_int_range(500, 60000), default=4000)

    p_lck = sub.add_parser(
        "lock",
        parents=[common],
        help="unlock or configure battery lock-out (locking requires --confirm-lock)",
    )
    _add_write_common(p_lck)
    p_lck.add_argument("mode", choices=("unlock", "manual", "proximity", "delayed", "scheduled"))
    p_lck.add_argument("--epoch", type=int, default=None, help="UTC Unix time for delayed lock")
    p_lck.add_argument(
        "--days", nargs="*", default=[], help="weekdays (sun..sat) for scheduled lock"
    )
    p_lck.add_argument("--lock-time", default="", help="HH:MM (00/30 min) for scheduled lock")
    p_lck.add_argument("--unlock-time", default="", help="HH:MM (00/30 min) for scheduled unlock")
    p_lck.add_argument("--tz-offset-min", type=int, default=0, help="timezone offset in minutes")
    p_lck.add_argument(
        "--confirm-lock",
        action="store_true",
        help="required acknowledgment for enabling any lock mode (no physical reset exists)",
    )

    p_pk = sub.add_parser(
        "passkey",
        parents=[common],
        help="set or clear pack passkey (requires --confirm-passkey; irreversible if lost)",
    )
    _add_write_common(p_pk, with_passkey=False)
    p_pk.add_argument("action", choices=("set", "clear"))
    p_pk.add_argument("--old", default="", help="current 8-byte passkey (blank if unset)")
    p_pk.add_argument("--new", default="", help="new 8-byte passkey (required for 'set')")
    p_pk.add_argument(
        "--confirm-passkey",
        action="store_true",
        help="required acknowledgment for changing/clearing the pack passkey",
    )


def _resolve_helper(args: argparse.Namespace) -> Path:
    if args.helper is not None:
        helper: Path = args.helper
        return helper
    return build_helper(default_build_config(REPO_ROOT)).exe


def _print_outcome(outcome: CommandOutcome, *, as_json: bool) -> int:
    if as_json:
        print(json.dumps(asdict(outcome), indent=2))
    else:
        print(f"{outcome.command} -> {outcome.status} (response={outcome.response_hex or 'none'})")
    return 0 if outcome.ok else 5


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

    def send_fn(address: str, payload: bytes) -> CommandOutcome:
        return send_command(BridgeRunner(_resolve_helper(args)), address, payload)

    def edr_fn(address: str, kind: str, start: int) -> list[EdrRecordPacket]:
        return request_edr_records(
            BridgeRunner(_resolve_helper(args)), address, kind, start_record=start
        )

    server = create_dashboard_server(
        args.host,
        args.port,
        data_dir=args.data_dir,
        scan_fn=scan_fn,
        read_fn=read_fn,
        send_fn=send_fn,
        edr_fn=edr_fn,
        allow_dangerous_writes=args.allow_dangerous_writes,
    )
    host_raw, port = server.server_address[:2]
    host = host_raw.decode() if isinstance(host_raw, bytes) else host_raw
    mode_note = "DANGEROUS WRITES ENABLED" if args.allow_dangerous_writes else "safe controls only"
    print(f"serving dashboard at http://{host}:{port} ({mode_note}; Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


def _cmd_rename(args: argparse.Namespace) -> int:
    payload = encode_rename(args.name)
    outcome = send_command(
        BridgeRunner(_resolve_helper(args)), args.address, payload, timeout_ms=args.timeout_ms
    )
    return _print_outcome(outcome, as_json=args.json)


def _cmd_locate(args: argparse.Namespace) -> int:
    payload = encode_locate(args.mode, parse_passkey(args.passkey))
    outcome = send_command(
        BridgeRunner(_resolve_helper(args)), args.address, payload, timeout_ms=args.timeout_ms
    )
    return _print_outcome(outcome, as_json=args.json)


def _cmd_sync_rtc(args: argparse.Namespace) -> int:
    epoch = args.epoch if args.epoch is not None else int(datetime.now(UTC).timestamp())
    payload = encode_sync_rtc(epoch, parse_passkey(args.passkey))
    outcome = send_command(
        BridgeRunner(_resolve_helper(args)), args.address, payload, timeout_ms=args.timeout_ms
    )
    return _print_outcome(outcome, as_json=args.json)


def _cmd_alerts(args: argparse.Namespace) -> int:
    names = [] if args.clear else list(args.enable)
    payload = encode_audio_alerts(names, parse_passkey(args.passkey))
    outcome = send_command(
        BridgeRunner(_resolve_helper(args)), args.address, payload, timeout_ms=args.timeout_ms
    )
    return _print_outcome(outcome, as_json=args.json)


def _cmd_check_passkey(args: argparse.Namespace) -> int:
    outcome = send_command(
        BridgeRunner(_resolve_helper(args)),
        args.address,
        encode_check_passkey(),
        timeout_ms=args.timeout_ms,
    )
    return _print_outcome(outcome, as_json=args.json)


def _cmd_edr(args: argparse.Namespace) -> int:
    records = request_edr_records(
        BridgeRunner(_resolve_helper(args)),
        args.address,
        args.kind,
        start_record=args.start,
        notify_wait_ms=args.wait_ms,
        timeout_ms=args.timeout_ms,
    )
    if args.json:
        print(
            json.dumps(
                [
                    {"ts": r.ts, "raw_hex": r.raw_hex, "fields": [asdict(f) for f in r.fields]}
                    for r in records
                ],
                indent=2,
            )
        )
    else:
        print(f"received {len(records)} packet(s) for {args.kind}")
        for r in records:
            summary = ", ".join(f"{f.key}={f.value}" for f in r.fields)
            print(f"  [{r.ts}] {summary}  ({r.raw_hex})")
    return 0


def _cmd_lock(args: argparse.Namespace) -> int:
    if args.mode != "unlock" and not args.confirm_lock:
        print(_LOCK_WARNING, file=sys.stderr)
        return 2
    pk = parse_passkey(args.passkey)
    if args.mode == "unlock":
        payload = encode_unlock(pk)
    elif args.mode == "manual":
        payload = encode_manual_lock(pk)
    elif args.mode == "proximity":
        payload = encode_proximity_lock(pk)
    elif args.mode == "delayed":
        if args.epoch is None:
            print("error: delayed lock requires --epoch", file=sys.stderr)
            return 2
        payload = encode_delayed_lock(args.epoch, pk)
    else:
        payload = encode_scheduled_lock(
            args.days, args.lock_time, args.unlock_time, pk, tz_offset_min=args.tz_offset_min
        )
    outcome = send_command(
        BridgeRunner(_resolve_helper(args)), args.address, payload, timeout_ms=args.timeout_ms
    )
    return _print_outcome(outcome, as_json=args.json)


def _cmd_passkey(args: argparse.Namespace) -> int:
    if not args.confirm_passkey:
        print(_PASSKEY_WARNING, file=sys.stderr)
        return 2
    old_pk = parse_passkey(args.old)
    if args.action == "clear":
        new_pk = bytes(8)
    else:
        if not args.new:
            print("error: passkey set requires --new", file=sys.stderr)
            return 2
        new_pk = parse_passkey(args.new)
    payload = encode_set_passkey(old_pk, new_pk)
    outcome = send_command(
        BridgeRunner(_resolve_helper(args)), args.address, payload, timeout_ms=args.timeout_ms
    )
    return _print_outcome(outcome, as_json=args.json)


_COMMANDS: dict[str, Callable[[argparse.Namespace], int]] = {
    "build-helper": _cmd_build_helper,
    "scan": _cmd_scan,
    "read": _cmd_read,
    "dashboard": _cmd_dashboard,
    "rename": _cmd_rename,
    "locate": _cmd_locate,
    "sync-rtc": _cmd_sync_rtc,
    "alerts": _cmd_alerts,
    "check-passkey": _cmd_check_passkey,
    "edr": _cmd_edr,
    "lock": _cmd_lock,
    "passkey": _cmd_passkey,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(verbose=args.verbose)
    try:
        return _COMMANDS[args.command](args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except RidgidBatteryError as exc:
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

# <FILE>src/ridgid_battery/orc_cli.py</FILE> - <DESC>ridgid-battery CLI: argument parsing, command orchestration, safety guards, exit codes.</DESC>
# <VERS>END OF VERSION: 0.4.0</VERS>
