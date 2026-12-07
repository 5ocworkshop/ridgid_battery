# <FILE>tests/test_fnc_load_snapshots.py</FILE> - <DESC>Tests for loading and re-decoding saved snapshot JSON files.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Web dashboard slice.</WCTX>
# <CLOG>Created tests for snapshot discovery, chronological sorting, re-decoding, and empty/invalid handling.</CLOG>
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ridgid_battery.fnc_decode_snapshot import decode_snapshot
from ridgid_battery.fnc_load_snapshots import load_all_snapshots, load_snapshot_file
from ridgid_battery.fnc_save_snapshot import save_snapshot
from tests.fakes import fixture_snapshot


def test_load_missing_dir_returns_empty(tmp_path: Path) -> None:
    assert load_all_snapshots(tmp_path / "does_not_exist") == {}


def test_load_redecodes_saved_snapshot_and_sorts_chronologically(tmp_path: Path) -> None:
    snap = fixture_snapshot()
    t1 = datetime(2026, 12, 7, 19, 0, 0, tzinfo=UTC)
    t2 = datetime(2026, 12, 7, 19, 10, 0, tzinfo=UTC)
    p2 = save_snapshot(tmp_path, snap, decode_snapshot(snap, t2), t2)
    p1 = save_snapshot(tmp_path, snap, [], t1)  # stale/empty decoded list on disk

    loaded = load_all_snapshots(tmp_path)
    assert list(loaded) == ["F8F005000001"]
    snaps = loaded["F8F005000001"]
    assert [s.path for s in snaps] == [p1, p2]
    # Re-decoded from raw characteristics even though p1 had empty decoded list on disk
    by_key = {f.key: f for f in snaps[0].fields}
    assert by_key["total_charge_cycles"].value == 34
    assert by_key["pack_voltage_v"].value == 20.634


def test_load_snapshot_rejects_bad_schema(tmp_path: Path) -> None:
    bad = tmp_path / "bad-snapshot.json"
    bad.write_text(json.dumps({"schema": 99}))
    with pytest.raises(ValueError, match="schema"):
        load_snapshot_file(bad)


# <FILE>tests/test_fnc_load_snapshots.py</FILE> - <DESC>Tests for loading and re-decoding saved snapshot JSON files.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
