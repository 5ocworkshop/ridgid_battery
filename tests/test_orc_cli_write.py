# <FILE>tests/test_orc_cli_write.py</FILE> - <DESC>CLI acceptance tests for safe control commands and hard-guarded lock/passkey commands.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>GATT write/control slice with strict lock/passkey safety guards.</WCTX>
# <CLOG>Added CLI tests for rename, locate, sync-rtc, alerts, check-passkey, edr, and lock/passkey confirmation gates.</CLOG>
from pathlib import Path

import pytest

from ridgid_battery.col_encode_ridgid import (
    COMMAND_CHAR_UUID,
    EDR_CHAR_UUID,
    RESPONSE_CHAR_UUID,
    RIDGID_SERVICE_UUID,
)
from ridgid_battery.orc_cli import main
from tests.fakes import END, make_fake_helper, recorded_argv

HELLO_V2 = {"type": "hello", "schema": 2, "helper": "ridgid-ble-bridge", "version": "0.2.0"}
DEV = {
    "type": "device",
    "address": "F8F005000001",
    "name": "RIDGID Battery",
    "connection": "Connected",
}


def _ok_helper(tmp_path: Path, opcode_hex: str, status_hex: str = "00") -> Path:
    return make_fake_helper(
        tmp_path,
        [
            HELLO_V2,
            DEV,
            {
                "type": "write",
                "service": RIDGID_SERVICE_UUID,
                "uuid": COMMAND_CHAR_UUID,
                "status": "Success",
                "bytes": 10,
            },
            {
                "type": "notify",
                "ts": "2026-12-07T21:30:00.100Z",
                "uuid": RESPONSE_CHAR_UUID,
                "value": f"{opcode_hex}{status_hex}{status_hex}" + "00" * 8,
            },
            END,
        ],
    )


def test_safe_cli_commands_succeed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe = _ok_helper(tmp_path, "05")
    rc = main(["locate", "f8:f0:05:00:00:01", "--mode", "both", "--helper", str(exe)])
    assert rc == 0
    assert "SUCCESS" in capsys.readouterr().out
    assert "05000000000000000003" in recorded_argv(tmp_path)

    exe_name = _ok_helper(tmp_path, "02")
    assert main(["rename", "F8F005000001", "Bench 6Ah", "--helper", str(exe_name)]) == 0
    assert "02000000000000000042656e636820364168000000000000" in recorded_argv(tmp_path)

    exe_chk = _ok_helper(tmp_path, "08", "0b")
    assert main(["check-passkey", "F8F005000001", "--helper", str(exe_chk)]) == 0
    assert "PASSKEY_IS_NOT_DEFINED" in capsys.readouterr().out

    exe_rtc = _ok_helper(tmp_path, "06")
    assert (
        main(["sync-rtc", "F8F005000001", "--epoch", "1796678400", "--helper", str(exe_rtc)]) == 0
    )
    assert "0600000000000000006b172300" in recorded_argv(tmp_path)

    exe_alerts = _ok_helper(tmp_path, "04")
    assert (
        main(
            [
                "alerts",
                "F8F005000001",
                "--enable",
                "BELOW_10_PERCENT",
                "DONE_CHARGING",
                "--helper",
                str(exe_alerts),
            ]
        )
        == 0
    )
    assert "04000000000000000009" in recorded_argv(tmp_path)


def test_edr_cli_streams_notifications(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exe = make_fake_helper(
        tmp_path,
        [
            HELLO_V2,
            DEV,
            {
                "type": "write",
                "service": RIDGID_SERVICE_UUID,
                "uuid": COMMAND_CHAR_UUID,
                "status": "Success",
                "bytes": 13,
            },
            {
                "type": "notify",
                "ts": "2026-12-07T21:30:00.200Z",
                "uuid": EDR_CHAR_UUID,
                "value": "c312c08210201023102081c412008310281020001879",
            },
            END,
        ],
    )
    rc = main(["edr", "F8F005000001", "--kind", "edr-priority", "--helper", str(exe)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "4803" in out
    assert "0x20b" in out


def test_lock_and_passkey_refuse_without_explicit_confirm(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exe = _ok_helper(tmp_path, "03")
    rc = main(["lock", "F8F005000001", "manual", "--helper", str(exe)])
    assert rc == 2
    err = capsys.readouterr().err
    assert "--confirm-lock" in err
    assert not (tmp_path / "argv.json").exists()

    rc_pk = main(["passkey", "F8F005000001", "set", "--new", "12345678", "--helper", str(exe)])
    assert rc_pk == 2
    err_pk = capsys.readouterr().err
    assert "--confirm-passkey" in err_pk
    assert not (tmp_path / "argv.json").exists()

    # Unlock is safe and does not require --confirm-lock
    assert main(["lock", "F8F005000001", "unlock", "--helper", str(exe)]) == 0
    assert "0300000000000000000100" in recorded_argv(tmp_path)

    # With explicit confirmation, manual lock proceeds
    assert main(["lock", "F8F005000001", "manual", "--confirm-lock", "--helper", str(exe)]) == 0
    assert "0300000000000000000101" in recorded_argv(tmp_path)


# <FILE>tests/test_orc_cli_write.py</FILE> - <DESC>CLI acceptance tests for safe control commands and hard-guarded lock/passkey commands.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
