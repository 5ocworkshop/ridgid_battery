# <FILE>tests/test_ui_render_report.py</FILE> - <DESC>Tests for the decoded battery report text.</DESC>
# <VERS>VERSION: 0.3.0</VERS>
# <WCTX>Two-pack protocol decoding (all 24 standard R8400806 characteristics decoded).</WCTX>
# <CLOG>Updated report section checks to verify zero Undecoded section on standard snapshot and explicit Undecoded ordering when unknown UUID is present.</CLOG>
from dataclasses import replace
from datetime import UTC, datetime

from ridgid_battery.dto_bridge import Characteristic
from ridgid_battery.fnc_decode_snapshot import decode_snapshot
from ridgid_battery.ui_render_report import render_report
from tests.fakes import fixture_snapshot

CAPTURED = datetime(2026, 12, 7, 19, 7, 0, tzinfo=UTC)


def test_report_sections_values_and_confidence() -> None:
    snap = fixture_snapshot()
    text = render_report(snap, decode_snapshot(snap, CAPTURED), CAPTURED)
    assert "RIDGID Battery  F8:F0:05:00:00:01" in text
    assert "R8400806" in text
    for heading in ("Identity", "Cells", "Pack", "Status", "Clock", "History", "Control"):
        assert f"── {heading}" in text
    assert "── Undecoded" not in text
    line = next(ln for ln in text.splitlines() if "Cell 1 max voltage (charge)" in ln)
    assert "4.174 V" in line
    assert "[med]" in line
    assert "[high]" in next(ln for ln in text.splitlines() if "Temperature" in ln)
    assert "Total charge cycles" in text
    assert "[20.625, 20.673, 20.730, 20.774, 20.786] V" in text
    assert "all zero" in text
    assert "write-only" in text


def test_identity_precedes_cells_and_undecoded_appears_last() -> None:
    snap = fixture_snapshot()
    extra = Characteristic(
        service="s",
        uuid="deadbeef-0000-0000-0000-000000000000",
        handle=99,
        props=("Read",),
        status="Success",
        value=b"\x01\x02",
    )
    snap_with_unk = replace(snap, characteristics=(*snap.characteristics, extra))
    text = render_report(snap_with_unk, decode_snapshot(snap_with_unk, CAPTURED), CAPTURED)
    assert text.index("── Identity") < text.index("── Cells") < text.index("── Undecoded")


# <FILE>tests/test_ui_render_report.py</FILE> - <DESC>Tests for the decoded battery report text.</DESC>
# <VERS>END OF VERSION: 0.3.0</VERS>
