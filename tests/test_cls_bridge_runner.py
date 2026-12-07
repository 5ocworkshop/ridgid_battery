# <FILE>tests/test_cls_bridge_runner.py</FILE> - <DESC>Tests for running the helper process and mapping its output/errors.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan) and slice 2 (read).</WCTX>
# <CLOG>Created runner tests using real subprocesses of a fake helper.</CLOG>
from pathlib import Path

import pytest

from ridgid_battery.cls_bridge_runner import BridgeRunner
from ridgid_battery.errors import (
    BridgeProtocolError,
    DeviceNotFoundError,
    GattError,
    HelperBuildError,
    HelperTimeoutError,
    RadioUnavailableError,
)
from tests.fakes import END, HELLO, make_fake_helper, recorded_argv

ADV = {
    "type": "adv",
    "ts": "t",
    "address": "F8F005000001",
    "rssi": -60,
    "name": "RIDGID Battery",
    "adv_type": "ConnectableUndirected",
    "service_uuids": [],
    "manufacturer": [],
}


def test_scan_returns_advertisements_and_passes_seconds(tmp_path: Path) -> None:
    exe = make_fake_helper(tmp_path, [HELLO, ADV, ADV, END])
    advs = BridgeRunner(exe, grace_s=5).scan(seconds=3)
    assert len(advs) == 2
    assert advs[0].address == "F8F005000001"
    assert recorded_argv(tmp_path) == ["scan", "--seconds", "3"]


def test_read_collects_device_and_characteristics(tmp_path: Path) -> None:
    exe = make_fake_helper(
        tmp_path,
        [
            HELLO,
            {
                "type": "device",
                "address": "F8F005000001",
                "name": "RIDGID Battery",
                "connection": "Connected",
            },
            {
                "type": "char",
                "service": "s",
                "uuid": "u1",
                "handle": 2,
                "props": ["Read"],
                "status": "Success",
                "value": "00ff",
            },
            END,
        ],
    )
    snap = BridgeRunner(exe, grace_s=5).read("F8F005000001", timeout_ms=9000)
    assert snap.device.name == "RIDGID Battery"
    assert [c.uuid for c in snap.characteristics] == ["u1"]
    assert snap.characteristics[0].value == b"\x00\xff"
    assert recorded_argv(tmp_path) == ["read", "--address", "F8F005000001", "--timeout-ms", "9000"]


@pytest.mark.parametrize(
    ("code", "exc"),
    [
        ("device_not_found", DeviceNotFoundError),
        ("radio_unavailable", RadioUnavailableError),
        ("gatt_failed", GattError),
        ("internal", BridgeProtocolError),
    ],
)
def test_helper_error_lines_map_to_typed_errors(
    tmp_path: Path, code: str, exc: type[Exception]
) -> None:
    exe = make_fake_helper(
        tmp_path, [HELLO, {"type": "error", "code": code, "message": "boom"}], exit_code=4
    )
    with pytest.raises(exc, match="boom"):
        BridgeRunner(exe, grace_s=5).scan(seconds=1)


def test_missing_hello_is_protocol_error(tmp_path: Path) -> None:
    exe = make_fake_helper(tmp_path, [ADV, END])
    with pytest.raises(BridgeProtocolError, match="hello"):
        BridgeRunner(exe, grace_s=5).scan(seconds=1)


def test_missing_end_is_protocol_error_with_stderr(tmp_path: Path) -> None:
    exe = make_fake_helper(tmp_path, [HELLO, ADV], exit_code=0, stderr="crashed hard")
    with pytest.raises(BridgeProtocolError, match="crashed hard"):
        BridgeRunner(exe, grace_s=5).scan(seconds=1)


def test_hung_helper_times_out(tmp_path: Path) -> None:
    exe = make_fake_helper(tmp_path, [HELLO, END], sleep_s=10)
    with pytest.raises(HelperTimeoutError):
        BridgeRunner(exe, grace_s=0.5).scan(seconds=0)


def test_missing_executable(tmp_path: Path) -> None:
    with pytest.raises(HelperBuildError, match="not found"):
        BridgeRunner(tmp_path / "nope.exe", grace_s=1).scan(seconds=1)


# <FILE>tests/test_cls_bridge_runner.py</FILE> - <DESC>Tests for running the helper process and mapping its output/errors.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
