# <FILE>tests/test_ui_render_scan.py</FILE> - <DESC>Tests for the human-readable scan table.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created rendering tests for found, none-found, and all-devices modes.</CLOG>
from ridgid_battery.fnc_summarize_scan import ScannedDevice
from ridgid_battery.ui_render_scan import render_scan

DEV = ScannedDevice(
    address="F8F005000001",
    name="RIDGID Battery",
    best_rssi=-58,
    last_rssi=-61,
    count=12,
    first_seen="2026-12-07T19:00:00.000Z",
    last_seen="2026-12-07T19:00:14.500Z",
    adv_types=("ConnectableUndirected", "ScanResponse"),
    service_uuids=(),
    is_ridgid=True,
)


def test_render_found() -> None:
    text = render_scan([DEV], total_devices=7, seconds=15, ridgid_only=True)
    assert "1 RIDGID battery found" in text
    assert "7 BLE devices heard in 15 s" in text
    assert "F8:F0:05:00:00:01" in text
    assert "RIDGID Battery" in text
    assert "-58" in text
    assert "12" in text


def test_render_none_found_gives_wake_hint() -> None:
    text = render_scan([], total_devices=3, seconds=10, ridgid_only=True)
    assert "0 RIDGID batteries found" in text
    assert "wake" in text.lower()


def test_render_all_marks_ridgid() -> None:
    other = ScannedDevice(
        address="AAAAAAAAAAAA",
        name="",
        best_rssi=-80,
        last_rssi=-80,
        count=1,
        first_seen="t",
        last_seen="t",
        adv_types=("NonConnectableUndirected",),
        service_uuids=(),
        is_ridgid=False,
    )
    text = render_scan([DEV, other], total_devices=2, seconds=5, ridgid_only=False)
    assert "(no name)" in text
    ridgid_line = next(ln for ln in text.splitlines() if "F8:F0:05" in ln)
    assert ridgid_line.startswith("*")


# <FILE>tests/test_ui_render_scan.py</FILE> - <DESC>Tests for the human-readable scan table.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
