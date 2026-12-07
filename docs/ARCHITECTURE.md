<!-- <FILE>docs/ARCHITECTURE.md</FILE> - <DESC>Module plan and helper JSON-lines boundary contract for rigid_battery.</DESC> -->
<!-- <VERS>VERSION: 0.2.0</VERS> -->
<!-- <WCTX>Web dashboard slice (static HTML export + local stdlib HTTP server).</WCTX> -->
<!-- <CLOG>Added fnc_load_snapshots, ui_render_dashboard, and orc_dashboard_server modules to the architecture plan.</CLOG> -->

# Architecture

```
 WSL (this repo)                                   Windows (nothing installed)
 ┌───────────────────────────────┐   JSON lines   ┌────────────────────────────────────┐
 │ rigid-battery CLI (Python/uv) │ ◀───────────── │ build/rigid-ble-bridge.exe         │
 │  scan / read / log            │   stdout       │  compiled from helper/*.cs by the  │
 │  decode → report, JSONL logs  │ ─────────────▶ │  in-box csc.exe (C# 5); read-only  │
 └───────────────────────────────┘   argv         │  WinRT Bluetooth LE ──▶ battery    │
                                                  └────────────────────────────────────┘
```

## Modules

| Path | Responsibility | Not responsible for |
|---|---|---|
| `helper/*.cs` | Windows BLE I/O: advertisement scan, GATT enumerate+read. Emits contract v1 JSON lines. | Any protocol decoding; any GATT write. |
| `src/rigid_battery/dto_bridge.py` | Boundary DTOs mirroring contract v1 (frozen dataclasses). | Decoded meaning. |
| `src/rigid_battery/fnc_parse_bridge_line.py` | One JSON line → DTO, strict validation, `BridgeProtocolError`. | Process management. |
| `src/rigid_battery/fnc_build_helper.py` | Compile helper with csc; skip when source hash unchanged; atomic output. | Running it. |
| `src/rigid_battery/cls_bridge_runner.py` | Run helper, stream/parse lines, timeout, map helper `error` lines to typed errors. | Decoding. |
| `src/rigid_battery/fnc_decode_snapshot.py` + `col_*` | Snapshot → `DecodedField` list with confidence + raw hex. | I/O. |
| `src/rigid_battery/fnc_load_snapshots.py` | Load saved `*-snapshot.json` files from `data/` and re-decode with current decoders. | Rendering or BLE. |
| `src/rigid_battery/ui_*.py` | Text rendering of scan/report output and self-contained HTML web dashboard (`ui_render_dashboard.py`). | Logic / BLE I/O. |
| `src/rigid_battery/orc_dashboard_server.py` | Local stdlib HTTP server serving dashboard HTML + read-only `/api/batteries`, `/api/scan`, `/api/read`. | Protocol decoding. |
| `src/rigid_battery/orc_cli.py` | argparse, command orchestration (`build-helper`, `scan`, `read`, `dashboard`), exit codes, run-stamped outputs. | Decoding rules. |

Dependency direction: `orc_cli → {cls_bridge_runner, fnc_build_helper, fnc_decode_snapshot, fnc_load_snapshots, orc_dashboard_server, ui_*} → dto_*/col_*`. DTO and `col_` modules import nothing from the package except other DTOs/errors.

## Helper contract v1 (provider: `helper/`, consumer: `cls_bridge_runner`)

Invocation: `rigid-ble-bridge.exe scan --seconds N` | `rigid-ble-bridge.exe read --address HEX12 [--timeout-ms N]`.
Output: UTF-8, one JSON object per line on stdout; diagnostics on stderr. Addresses are 12 upper-case hex digits, byte values are lower-case hex strings without separators. Timestamps are ISO-8601 UTC.

| `type` | Fields |
|---|---|
| `hello` (always first) | `schema`=1, `helper`, `version` |
| `adv` | `ts`, `address`, `rssi` (int dBm), `name` (str, may be empty), `adv_type`, `service_uuids` (list), `manufacturer` (list of `{company:int,data:hex}`) |
| `device` | `address`, `name`, `connection` |
| `char` | `service`, `uuid`, `handle` (int), `props` (list), `status`, `value` (hex or null) |
| `error` | `code` (`bad_args`, `device_not_found`, `gatt_failed`, `radio_unavailable`, `internal`), `message` |
| `end` (always last on success) | `ok`=true |

Exit code 0 with `end`; non-zero after an `error` line. Unknown `type` values must be rejected by the consumer (schema bump required to add types).

## CLI exit codes

0 ok · 2 usage · 3 helper build/toolchain missing · 4 device not found / radio unavailable · 5 helper protocol or GATT failure · 1 uncategorized.

## Outputs

Snapshots and logs go to `data/` (gitignored), run-stamped (`data/<address>/<UTC stamp>-snapshot.json`, `…-log.jsonl`); `log` also writes an atomic `status.json` heartbeat.

<!-- <FILE>docs/ARCHITECTURE.md</FILE> - <DESC>Module plan and helper JSON-lines boundary contract for rigid_battery.</DESC> -->
<!-- <VERS>END OF VERSION: 0.2.0</VERS> -->
