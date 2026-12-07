# <FILE>tests/test_ui_render_dashboard.py</FILE> - <DESC>Tests for the self-contained HTML battery dashboard renderer.</DESC>
# <VERS>VERSION: 0.2.1</VERS>
# <WCTX>Public repository cleanup.</WCTX>
# <CLOG>Anonymized second battery test address and checked taper label.</CLOG>
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from ridgid_battery.fnc_decode_snapshot import decode_snapshot
from ridgid_battery.fnc_load_snapshots import StoredSnapshot
from ridgid_battery.ui_render_dashboard import render_dashboard
from tests.fakes import fixture_snapshot

CAPTURED = datetime(2026, 12, 7, 19, 7, 0, tzinfo=UTC)


def _stored(addr: str = "F8F005000001", name: str = "RIDGID Battery") -> StoredSnapshot:
    snap = fixture_snapshot()
    snap = replace(snap, device=replace(snap.device, address=addr, name=name))
    return StoredSnapshot(
        path=Path(f"data/{addr}/20261207T190700Z-snapshot.json"),
        captured=CAPTURED,
        snapshot=snap,
        fields=decode_snapshot(snap, CAPTURED),
    )


def test_render_dashboard_shows_telemetry_and_svg_charts() -> None:
    html = render_dashboard({"F8F005000001": [_stored()]})
    assert "<!doctype html>" in html.lower()
    assert "R8400806" in html
    assert "6 Ah" in html
    assert "20.634" in html
    assert "FULL" in html
    assert "22 °C" in html
    assert "71.6 °F" in html
    assert "34" in html
    assert "324.73" in html
    assert "126.45" in html
    assert "4.174" in html
    assert "1.788" in html
    assert "<svg" in html
    assert "OVER_TEMP_SHUT_DOWN" in html
    assert "USER_DEFINED_NAME" in html
    assert "0 mA" in html
    assert "Last OCTANE tool" in html
    # No external CDN links
    assert "https://" not in html
    assert "http://" not in html


def test_render_dashboard_escapes_html_and_supports_multiple_batteries() -> None:
    s1 = _stored("F8F005000001", "Pack <script>alert(1)</script>")
    s2 = _stored("AABBCCDDEEFF", "Second Pack")
    html = render_dashboard({"F8F005000001": [s1], "AABBCCDDEEFF": [s2]}, selected="AABBCCDDEEFF")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "AA:BB:CC:DD:EE:FF" in html
    assert "F8:F0:05:00:00:01" in html


def test_render_dashboard_empty_state_and_live_api_flag() -> None:
    static_empty = render_dashboard({})
    assert "No battery snapshots" in static_empty
    assert 'id="btn-scan"' not in static_empty

    live_html = render_dashboard({"F8F005000001": [_stored()]}, live_api=True)
    assert 'id="btn-scan"' in live_html
    assert 'id="btn-read"' in live_html


def test_render_dashboard_shows_octane_tool_and_idle_edr() -> None:
    snap = fixture_snapshot()
    chars = tuple(
        replace(c, value=b"0|0|R860443" + bytes(29))
        if c.uuid == "5a11c2c8-06df-4054-8912-9120d527c5e5"
        else replace(c, value=b"\x00")
        if c.uuid == "d3bbe6b2-92e0-4554-8fc8-e62ff62d5616"
        else c
        for c in snap.characteristics
    )
    snap2 = replace(snap, characteristics=chars)
    stored = StoredSnapshot(
        path=Path("data/F8F005000002/20261207T195405Z-snapshot.json"),
        captured=CAPTURED,
        snapshot=snap2,
        fields=decode_snapshot(snap2, CAPTURED),
    )
    html = render_dashboard({"F8F005000002": [stored]})
    assert "R860443" in html
    assert "#— · —" not in html
    assert "Taper:" in html


# <FILE>tests/test_ui_render_dashboard.py</FILE> - <DESC>Tests for the self-contained HTML battery dashboard renderer.</DESC>
# <VERS>END OF VERSION: 0.2.1</VERS>
