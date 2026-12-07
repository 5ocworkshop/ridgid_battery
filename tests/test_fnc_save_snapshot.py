# <FILE>tests/test_fnc_save_snapshot.py</FILE> - <DESC>Tests for run-stamped, non-clobbering snapshot persistence.</DESC>
# <VERS>VERSION: 0.2.1</VERS>
# <WCTX>Public repository cleanup.</WCTX>
# <CLOG>Removed legacy app wording from file header.</CLOG>
import json
from datetime import UTC, datetime
from pathlib import Path

from ridgid_battery.fnc_decode_snapshot import decode_snapshot
from ridgid_battery.fnc_save_snapshot import save_snapshot
from tests.fakes import fixture_snapshot

CAPTURED = datetime(2026, 12, 7, 19, 7, 0, tzinfo=UTC)


def test_saves_raw_and_decoded(tmp_path: Path) -> None:
    snap = fixture_snapshot()
    path = save_snapshot(tmp_path, snap, decode_snapshot(snap, CAPTURED), CAPTURED)
    assert path == tmp_path / "F8F005000001" / "20261207T190700Z-snapshot.json"
    doc = json.loads(path.read_text())
    assert doc["schema"] == 1
    assert doc["captured_utc"] == "2026-12-07T19:07:00Z"
    assert doc["device"]["address"] == "F8F005000001"
    assert len(doc["characteristics"]) == len(snap.characteristics)
    cells = [c for c in doc["characteristics"] if c["uuid"].startswith("087c88a6")]
    assert cells[0]["value"].startswith("104e")
    assert any(f["key"] == "cell_1_max_v" and f["value"] == 4.174 for f in doc["decoded"])
    assert not list(path.parent.glob("*.tmp"))


def test_never_clobbers_same_second(tmp_path: Path) -> None:
    snap = fixture_snapshot()
    first = save_snapshot(tmp_path, snap, [], CAPTURED)
    second = save_snapshot(tmp_path, snap, [], CAPTURED)
    assert first != second
    assert second.name == "20261207T190700Z-1-snapshot.json"


# <FILE>tests/test_fnc_save_snapshot.py</FILE> - <DESC>Tests for run-stamped, non-clobbering snapshot persistence.</DESC>
# <VERS>END OF VERSION: 0.2.1</VERS>
