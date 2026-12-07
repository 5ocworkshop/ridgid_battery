# <FILE>src/ridgid_battery/fnc_save_snapshot.py</FILE> - <DESC>Persist a snapshot document atomically under a unique run-stamped name.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 2 (read).</WCTX>
# <CLOG>Created atomic, non-clobbering snapshot save.</CLOG>
import json
import os
from datetime import datetime
from pathlib import Path

from ridgid_battery.col_snapshot_json import snapshot_document
from ridgid_battery.dto_bridge import Snapshot
from ridgid_battery.dto_decoded import DecodedField


def save_snapshot(
    data_dir: Path, snapshot: Snapshot, fields: list[DecodedField], captured: datetime
) -> Path:
    """Write data_dir/<address>/<UTC stamp>[-n]-snapshot.json; never overwrites."""
    folder = data_dir / snapshot.device.address
    folder.mkdir(parents=True, exist_ok=True)
    stamp = captured.strftime("%Y%m%dT%H%M%SZ")
    text = json.dumps(snapshot_document(snapshot, fields, captured), indent=2) + "\n"
    n = 0
    while True:
        target = folder / (f"{stamp}-snapshot.json" if n == 0 else f"{stamp}-{n}-snapshot.json")
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_text(text)
        try:
            os.link(tmp, target)  # atomic create-if-absent
        except FileExistsError:
            n += 1
            continue
        finally:
            tmp.unlink(missing_ok=True)
        return target


# <FILE>src/ridgid_battery/fnc_save_snapshot.py</FILE> - <DESC>Persist a snapshot document atomically under a unique run-stamped name.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
