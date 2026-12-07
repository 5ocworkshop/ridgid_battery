<!-- <FILE>docs/ARCHITECTURE.md</FILE> - <DESC>Module plan and helper JSON-lines boundary contract for ridgid_battery.</DESC> -->
<!-- <VERS>VERSION: 0.3.0</VERS> -->
<!-- <WCTX>GATT write/control slice (helper contract v2 + command encoders + guarded CLI/dashboard controls).</WCTX> -->
<!-- <CLOG>Bumped helper contract to v2 with generic write/notify transport and added col_encode_ridgid and fnc_send_command to module table.</CLOG> -->

# Architecture

```
 WSL (this repo)                                   Windows (nothing installed)
 ┌───────────────────────────────┐   JSON lines   ┌────────────────────────────────────┐
 │ ridgid-battery CLI (Python/uv) │ ◀───────────── │ build/ridgid-ble-bridge.exe         │
 │  scan / read / write / ui     │   stdout       │  compiled from helper/*.cs by the  │
 │  decode → report, JSONL, web  │ ─────────────▶ │  in-box csc.exe (C# 5); transport  │
 └───────────────────────────────┘   argv         │  WinRT Bluetooth LE ──▶ battery    │
                                                  └────────────────────────────────────┘
```

## Modules

| Path | Responsibility | Not responsible for |
|---|---|---|
| `helper/*.cs` | Windows BLE I/O: advertisement scan, GATT enumerate+read, generic GATT write+notify. Emits contract v2 JSON lines. | Any protocol decoding/encoding or safety policy. |
| `src/ridgid_battery/dto_bridge.py` | Boundary DTOs mirroring contract v1/v2 (frozen dataclasses). | Decoded meaning. |
| `src/ridgid_battery/fnc_parse_bridge_line.py` | One JSON line → DTO, strict validation, `BridgeProtocolError`. | Process management. |
| `src/ridgid_battery/fnc_build_helper.py` | Compile helper with csc; skip when source hash unchanged; atomic output. | Running it. |
| `src/ridgid_battery/cls_bridge_runner.py` | Run helper (`scan`, `read`, `write`), stream/parse lines, timeout, map helper `error` lines to typed errors. | Decoding/encoding. |
| `src/ridgid_battery/fnc_decode_snapshot.py` + `col_decode_*` | Snapshot → `DecodedField` list with confidence + raw hex. | I/O. |
| `src/ridgid_battery/col_encode_ridgid.py` | Pure command payload encoders and input/passkey/schedule validators for all GATT control opcodes. | I/O or BLE transport. |
| `src/ridgid_battery/fnc_send_command.py` | Send an encoded command via `BridgeRunner.write`, collect notifications + fallback status read, decode response. | CLI/HTTP policy or safety prompts. |
| `src/ridgid_battery/fnc_load_snapshots.py` | Load saved `*-snapshot.json` files from `data/` and re-decode with current decoders. | Rendering or BLE. |
| `src/ridgid_battery/ui_*.py` | Text rendering of scan/report output and self-contained HTML web dashboard (`ui_render_dashboard.py`). | Logic / BLE I/O. |
| `src/ridgid_battery/orc_dashboard_server.py` | Local stdlib HTTP server serving dashboard HTML + scan/read + safe control APIs (dangerous lock/passkey gated behind `--allow-dangerous-writes`). | Protocol encoding/decoding. |
| `src/ridgid_battery/orc_cli.py` | argparse, command orchestration (`build-helper`, `scan`, `read`, `dashboard`, `rename`, `locate`, `sync-rtc`, `alerts`, `check-passkey`, `edr`, guarded `lock`/`passkey`), exit codes. | Wire byte packing. |

Dependency direction: `orc_cli → {cls_bridge_runner, fnc_build_helper, fnc_decode_snapshot, fnc_load_snapshots, orc_dashboard_server, ui_*} → dto_*/col_*`. DTO and `col_` modules import nothing from the package except other DTOs/errors.

## Helper contract v2 (provider: `helper/`, consumer: `cls_bridge_runner`)

Invocation:
- `ridgid-ble-bridge.exe scan --seconds N`
- `ridgid-ble-bridge.exe read --address HEX12 [--timeout-ms N]`
- `ridgid-ble-bridge.exe write --address HEX12 --service UUID --char UUID --value HEX [--handshake HEX] [--notify-char UUID] [--notify-wait-ms N] [--notify-max N] [--response-char UUID] [--timeout-ms N]`

Output: UTF-8, one JSON object per line on stdout; diagnostics on stderr. Addresses are 12 upper-case hex digits, byte values are lower-case hex strings without separators. Timestamps are ISO-8601 UTC. Consumer accepts `schema` 1 or 2 for backward compatibility with contract v1 fixtures.

| `type` | Fields |
|---|---|
| `hello` (always first) | `schema`=2, `helper`, `version` |
| `adv` | `ts`, `address`, `rssi` (int dBm), `name` (str, may be empty), `adv_type`, `service_uuids` (list), `manufacturer` (list of `{company:int,data:hex}`) |
| `device` | `address`, `name`, `connection` |
| `char` | `service`, `uuid`, `handle` (int), `props` (list), `status`, `value` (hex or null) |
| `write` (v2) | `service`, `uuid`, `status`, `bytes` (int) |
| `notify` (v2) | `ts`, `uuid`, `value` (hex) |
| `error` | `code` (`bad_args`, `device_not_found`, `gatt_failed`, `radio_unavailable`, `internal`), `message` |
| `end` (always last on success) | `ok`=true |

Exit code 0 with `end`; non-zero after an `error` line. Unknown `type` values must be rejected by the consumer (schema bump required to add types).

## CLI exit codes

0 ok · 2 usage · 3 helper build/toolchain missing · 4 device not found / radio unavailable · 5 helper protocol or GATT failure · 1 uncategorized.

## Outputs

Snapshots and logs go to `data/` (gitignored), run-stamped (`data/<address>/<UTC stamp>-snapshot.json`, `…-log.jsonl`); `log` also writes an atomic `status.json` heartbeat.

<!-- <FILE>docs/ARCHITECTURE.md</FILE> - <DESC>Module plan and helper JSON-lines boundary contract for ridgid_battery.</DESC> -->
<!-- <VERS>END OF VERSION: 0.3.0</VERS> -->
