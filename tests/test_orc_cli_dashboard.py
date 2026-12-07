# <FILE>tests/test_orc_cli_dashboard.py</FILE> - <DESC>Acceptance tests for `ridgid-battery dashboard` static HTML export.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Web dashboard slice.</WCTX>
# <CLOG>Created CLI test verifying static dashboard generation from saved snapshots.</CLOG>
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ridgid_battery.fnc_decode_snapshot import decode_snapshot
from ridgid_battery.fnc_save_snapshot import save_snapshot
from ridgid_battery.orc_cli import main
from tests.fakes import fixture_snapshot

CAPTURED = datetime(2026, 12, 7, 19, 7, 0, tzinfo=UTC)


def test_dashboard_exports_static_html(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = tmp_path / "data"
    snap = fixture_snapshot()
    save_snapshot(data, snap, decode_snapshot(snap, CAPTURED), CAPTURED)
    out_file = tmp_path / "out.html"

    rc = main(["dashboard", "--data-dir", str(data), "--out", str(out_file)])
    assert rc == 0
    assert out_file.is_file()
    html = out_file.read_text()
    assert "R8400806" in html
    assert "20.634" in html
    assert str(out_file) in capsys.readouterr().out


# <FILE>tests/test_orc_cli_dashboard.py</FILE> - <DESC>Acceptance tests for `ridgid-battery dashboard` static HTML export.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
