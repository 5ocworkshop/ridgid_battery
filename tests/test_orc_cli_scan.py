# <FILE>tests/test_orc_cli_scan.py</FILE> - <DESC>Acceptance tests for `ridgid-battery scan` through the real CLI and subprocess path.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created table, JSON, and error-exit tests using a fake helper.</CLOG>
import json
from pathlib import Path

import pytest

from ridgid_battery.orc_cli import main
from tests.fakes import END, HELLO, make_fake_helper, recorded_argv


def _adv(address: str, rssi: int, name: str) -> dict[str, object]:
    return {
        "type": "adv",
        "ts": "2026-12-07T19:00:00.000Z",
        "address": address,
        "rssi": rssi,
        "name": name,
        "adv_type": "ConnectableUndirected",
        "service_uuids": [],
        "manufacturer": [],
    }


SCAN_LINES: list[dict[str, object] | str] = [
    HELLO,
    _adv("F8F005000001", -60, "RIDGID Battery"),
    _adv("AAAAAAAAAAAA", -40, "Galaxy Watch"),
    _adv("F8F005000001", -55, ""),
    END,
]


def test_scan_table(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe = make_fake_helper(tmp_path, SCAN_LINES)
    assert main(["scan", "--seconds", "2", "--helper", str(exe)]) == 0
    out = capsys.readouterr().out
    assert "1 RIDGID battery found" in out
    assert "F8:F0:05:00:00:01" in out
    assert "Galaxy" not in out
    assert recorded_argv(tmp_path) == ["scan", "--seconds", "2"]


def test_scan_all_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe = make_fake_helper(tmp_path, SCAN_LINES)
    assert main(["scan", "--seconds", "2", "--all", "--json", "--helper", str(exe)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert [d["address"] for d in payload["devices"]] == ["AAAAAAAAAAAA", "F8F005000001"]
    assert payload["devices"][1]["count"] == 2
    assert payload["devices"][1]["is_ridgid"] is True


def test_scan_radio_off_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe = make_fake_helper(
        tmp_path,
        [HELLO, {"type": "error", "code": "radio_unavailable", "message": "radio is Off"}],
        exit_code=3,
    )
    assert main(["scan", "--seconds", "1", "--helper", str(exe)]) == 4
    assert "radio is Off" in capsys.readouterr().err


def test_scan_rejects_bad_seconds(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["scan", "--seconds", "0"])
    assert exc.value.code == 2


# <FILE>tests/test_orc_cli_scan.py</FILE> - <DESC>Acceptance tests for `ridgid-battery scan` through the real CLI and subprocess path.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
