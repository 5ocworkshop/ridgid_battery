# <FILE>tests/test_orc_cli_read.py</FILE> - <DESC>Acceptance tests for `ridgid-battery read` through the CLI and subprocess path.</DESC>
# <VERS>VERSION: 0.2.1</VERS>
# <WCTX>Public repository cleanup.</WCTX>
# <CLOG>Removed legacy app wording from file header.</CLOG>
import json
from pathlib import Path

import pytest

from ridgid_battery.orc_cli import main
from tests.fakes import HELLO, fixture_lines, make_fake_helper, recorded_argv


def test_read_prints_report_and_saves(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe = make_fake_helper(tmp_path, list(fixture_lines()))
    data = tmp_path / "data"
    rc = main(["read", "f8:f0:05:00:00:01", "--helper", str(exe), "--data-dir", str(data)])
    assert rc == 0
    out = capsys.readouterr()
    assert "Cell 1 max voltage (charge)" in out.out
    assert "4.174 V" in out.out
    [saved] = (data / "F8F005000001").glob("*-snapshot.json")
    assert str(saved) in out.err
    assert recorded_argv(tmp_path)[:3] == ["read", "--address", "F8F005000001"]


def test_read_json_no_save(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe = make_fake_helper(tmp_path, list(fixture_lines()))
    data = tmp_path / "data"
    rc = main(
        [
            "read",
            "F8F005000001",
            "--json",
            "--no-save",
            "--helper",
            str(exe),
            "--data-dir",
            str(data),
        ]
    )
    assert rc == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["device"]["name"] == "RIDGID Battery"
    assert any(f["key"] == "model" and f["value"] == "R8400806" for f in doc["decoded"])
    assert not data.exists()


def test_read_device_not_found(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe = make_fake_helper(
        tmp_path,
        [HELLO, {"type": "error", "code": "device_not_found", "message": "unreachable (asleep?)"}],
        exit_code=3,
    )
    assert main(["read", "F8F005000001", "--helper", str(exe), "--no-save"]) == 4
    assert "asleep" in capsys.readouterr().err


def test_read_bad_address() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["read", "not-an-address"])
    assert exc.value.code == 2


# <FILE>tests/test_orc_cli_read.py</FILE> - <DESC>Acceptance tests for `ridgid-battery read` through the CLI and subprocess path.</DESC>
# <VERS>END OF VERSION: 0.2.1</VERS>
