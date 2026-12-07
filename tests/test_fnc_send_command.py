# <FILE>tests/test_fnc_send_command.py</FILE> - <DESC>Tests for contract v2 write/notify parsing, BridgeRunner.write, and send_command response decoding.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>GATT write/control slice (helper contract v2).</WCTX>
# <CLOG>Added contract v2 parser, BridgeRunner.write, and send_command tests covering notifications, fallback reads, and error responses.</CLOG>
from pathlib import Path

from ridgid_battery.cls_bridge_runner import BridgeRunner
from ridgid_battery.col_encode_ridgid import (
    COMMAND_CHAR_UUID,
    HANDSHAKE_BYTES,
    RESPONSE_CHAR_UUID,
    RIDGID_SERVICE_UUID,
    encode_locate,
)
from ridgid_battery.dto_bridge import Hello, NotifyPacket, WriteAck
from ridgid_battery.fnc_parse_bridge_line import parse_bridge_line
from ridgid_battery.fnc_send_command import send_command
from tests.fakes import END, make_fake_helper, recorded_argv

HELLO_V2 = {"type": "hello", "schema": 2, "helper": "ridgid-ble-bridge", "version": "0.2.0"}
DEV = {
    "type": "device",
    "address": "F8F005000001",
    "name": "RIDGID Battery",
    "connection": "Connected",
}


def test_parse_bridge_line_v2_write_and_notify() -> None:
    hello = parse_bridge_line(
        '{"type":"hello","schema":2,"helper":"ridgid-ble-bridge","version":"0.2.0"}'
    )
    assert hello == Hello(schema=2, helper="ridgid-ble-bridge", version="0.2.0")

    ack = parse_bridge_line(
        f'{{"type":"write","service":"{RIDGID_SERVICE_UUID}","uuid":"{COMMAND_CHAR_UUID}",'
        '"status":"Success","bytes":10}'
    )
    assert ack == WriteAck(
        service=RIDGID_SERVICE_UUID, uuid=COMMAND_CHAR_UUID, status="Success", bytes_written=10
    )

    note = parse_bridge_line(
        f'{{"type":"notify","ts":"2026-12-07T21:30:00.000Z","uuid":"{RESPONSE_CHAR_UUID}",'
        '"value":"0500000000000000000000"}'
    )
    assert note == NotifyPacket(
        ts="2026-12-07T21:30:00.000Z",
        uuid=RESPONSE_CHAR_UUID,
        value=bytes.fromhex("0500000000000000000000"),
    )


def test_send_command_prefers_final_notification_and_passes_handshake(tmp_path: Path) -> None:
    payload = encode_locate("both", bytes(8))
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
                "bytes": len(payload),
            },
            {
                "type": "notify",
                "ts": "2026-12-07T21:30:00.100Z",
                "uuid": RESPONSE_CHAR_UUID,
                "value": "0508080000000000000000",
            },
            {
                "type": "notify",
                "ts": "2026-12-07T21:30:00.350Z",
                "uuid": RESPONSE_CHAR_UUID,
                "value": "0500000000000000000000",
            },
            END,
        ],
    )
    outcome = send_command(BridgeRunner(exe), "F8F005000001", payload)
    assert outcome.ok is True
    assert outcome.command == "LOCATE_BATTERY (0x05)"
    assert outcome.status == "SUCCESS"
    argv = recorded_argv(tmp_path)
    assert argv[:4] == ["write", "--address", "F8F005000001", "--service"]
    assert HANDSHAKE_BYTES.hex() in argv
    assert payload.hex() in argv


def test_send_command_falls_back_to_response_char_and_flags_errors(tmp_path: Path) -> None:
    payload = encode_locate("audio", bytes(8))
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
                "bytes": len(payload),
            },
            {
                "type": "char",
                "service": RIDGID_SERVICE_UUID,
                "uuid": RESPONSE_CHAR_UUID,
                "handle": 65,
                "props": ["Read", "Notify"],
                "status": "Success",
                "value": "0507070000000000000000",
            },
            END,
        ],
    )
    outcome = send_command(BridgeRunner(exe), "F8F005000001", payload)
    assert outcome.ok is False
    assert outcome.status == "INVALID_PASSKEY"


# <FILE>tests/test_fnc_send_command.py</FILE> - <DESC>Tests for contract v2 write/notify parsing, BridgeRunner.write, and send_command response decoding.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
