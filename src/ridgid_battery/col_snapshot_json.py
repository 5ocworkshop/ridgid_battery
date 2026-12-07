# <FILE>src/ridgid_battery/col_snapshot_json.py</FILE> - <DESC>Serialize a snapshot plus decoded fields to the on-disk JSON document (schema 1).</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 2 (read); reused by slice 3 (log).</WCTX>
# <CLOG>Created snapshot_document.</CLOG>
from dataclasses import asdict
from datetime import datetime
from typing import Any

from ridgid_battery.dto_bridge import Snapshot
from ridgid_battery.dto_decoded import DecodedField

DOC_SCHEMA = 1


def iso_utc(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def snapshot_document(
    snapshot: Snapshot, fields: list[DecodedField], captured: datetime
) -> dict[str, Any]:
    """Raw bytes are kept as hex so future decoders can reprocess old captures."""
    return {
        "schema": DOC_SCHEMA,
        "captured_utc": iso_utc(captured),
        "device": asdict(snapshot.device),
        "characteristics": [
            {
                "service": c.service,
                "uuid": c.uuid,
                "handle": c.handle,
                "props": list(c.props),
                "status": c.status,
                "value": None if c.value is None else c.value.hex(),
            }
            for c in snapshot.characteristics
        ],
        "decoded": [asdict(f) for f in fields],
    }


# <FILE>src/ridgid_battery/col_snapshot_json.py</FILE> - <DESC>Serialize a snapshot plus decoded fields to the on-disk JSON document (schema 1).</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
