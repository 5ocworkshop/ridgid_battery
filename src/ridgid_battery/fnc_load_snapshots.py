# <FILE>src/ridgid_battery/fnc_load_snapshots.py</FILE> - <DESC>Load saved snapshot JSON files from disk and re-decode with current decoders.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Web dashboard slice.</WCTX>
# <CLOG>Created snapshot loader supporting per-battery chronological grouping and live re-decoding.</CLOG>
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from ridgid_battery.col_snapshot_json import DOC_SCHEMA
from ridgid_battery.dto_bridge import Characteristic, DeviceInfo, Snapshot
from ridgid_battery.dto_decoded import DecodedField
from ridgid_battery.fnc_decode_snapshot import decode_snapshot


@dataclass(frozen=True, slots=True)
class StoredSnapshot:
    path: Path
    captured: datetime
    snapshot: Snapshot
    fields: list[DecodedField]


def _parse_char(raw: dict[str, Any]) -> Characteristic:
    hex_val = raw.get("value")
    value = None if hex_val is None else bytes.fromhex(str(hex_val))
    return Characteristic(
        service=str(raw["service"]),
        uuid=str(raw["uuid"]).lower(),
        handle=int(raw["handle"]),
        props=tuple(str(p) for p in raw.get("props", ())),
        status=str(raw["status"]),
        value=value,
    )


def load_snapshot_file(path: Path) -> StoredSnapshot:
    """Parse one schema-1 snapshot JSON file and re-decode its raw characteristics."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("schema") != DOC_SCHEMA:
        raise ValueError(f"{path}: unsupported snapshot schema {doc.get('schema')!r}")
    captured = datetime.fromisoformat(str(doc["captured_utc"]))
    dev_raw = doc["device"]
    device = DeviceInfo(
        address=str(dev_raw["address"]).upper(),
        name=str(dev_raw["name"]),
        connection=str(dev_raw["connection"]),
    )
    chars = tuple(_parse_char(c) for c in doc["characteristics"])
    snapshot = Snapshot(device=device, characteristics=chars)
    fields = decode_snapshot(snapshot, captured)
    return StoredSnapshot(path=path, captured=captured, snapshot=snapshot, fields=fields)


def load_all_snapshots(data_dir: Path) -> dict[str, list[StoredSnapshot]]:
    """Load all saved snapshots under data_dir grouped by battery address (oldest first)."""
    if not data_dir.is_dir():
        return {}
    grouped: dict[str, list[StoredSnapshot]] = {}
    for file in sorted(data_dir.glob("*/*-snapshot.json")):
        stored = load_snapshot_file(file)
        grouped.setdefault(stored.snapshot.device.address, []).append(stored)
    return {
        addr: sorted(items, key=lambda s: (s.captured, s.path.name))
        for addr, items in sorted(grouped.items())
    }


# <FILE>src/ridgid_battery/fnc_load_snapshots.py</FILE> - <DESC>Load saved snapshot JSON files from disk and re-decode with current decoders.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
