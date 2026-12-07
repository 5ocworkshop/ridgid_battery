# <FILE>tests/test_fnc_parse_bridge_line.py</FILE> - <DESC>Contract tests for parsing helper JSON lines into DTOs.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan): helper contract v1.</WCTX>
# <CLOG>Created contract tests for every v1 message type and rejection paths.</CLOG>
import pytest

from ridgid_battery.dto_bridge import (
    Advertisement,
    BridgeEnd,
    BridgeError,
    Characteristic,
    DeviceInfo,
    Hello,
    ManufacturerData,
)
from ridgid_battery.errors import BridgeProtocolError
from ridgid_battery.fnc_parse_bridge_line import parse_bridge_line


def test_hello() -> None:
    msg = parse_bridge_line(
        '{"type":"hello","schema":1,"helper":"ridgid-ble-bridge","version":"0.1.0"}'
    )
    assert msg == Hello(schema=1, helper="ridgid-ble-bridge", version="0.1.0")


def test_hello_rejects_unsupported_schema() -> None:
    with pytest.raises(BridgeProtocolError, match="schema"):
        parse_bridge_line('{"type":"hello","schema":99,"helper":"x","version":"1"}')


def test_adv_full() -> None:
    line = (
        '{"type":"adv","ts":"2026-12-07T19:00:00.000Z","address":"F8F005000001","rssi":-61,'
        '"name":"RIDGID Battery","adv_type":"ConnectableUndirected",'
        '"service_uuids":["445f2252-f66d-4e4d-9ec6-8cf4ce917611"],'
        '"manufacturer":[{"company":1234,"data":"0a0b"}]}'
    )
    assert parse_bridge_line(line) == Advertisement(
        ts="2026-12-07T19:00:00.000Z",
        address="F8F005000001",
        rssi=-61,
        name="RIDGID Battery",
        adv_type="ConnectableUndirected",
        service_uuids=("445f2252-f66d-4e4d-9ec6-8cf4ce917611",),
        manufacturer=(ManufacturerData(company=1234, data=bytes([0x0A, 0x0B])),),
    )


def test_device_and_char() -> None:
    assert parse_bridge_line(
        '{"type":"device","address":"F8F005000001","name":"RIDGID Battery",'
        '"connection":"Connected"}'
    ) == DeviceInfo(address="F8F005000001", name="RIDGID Battery", connection="Connected")
    assert parse_bridge_line(
        '{"type":"char","service":"0000180a-0000-1000-8000-00805f9b34fb",'
        '"uuid":"00002a24-0000-1000-8000-00805f9b34fb","handle":10,"props":["Read"],'
        '"status":"Success","value":"5238343030383036"}'
    ) == Characteristic(
        service="0000180a-0000-1000-8000-00805f9b34fb",
        uuid="00002a24-0000-1000-8000-00805f9b34fb",
        handle=10,
        props=("Read",),
        status="Success",
        value=b"R8400806",
    )


def test_char_without_value() -> None:
    msg = parse_bridge_line(
        '{"type":"char","service":"s","uuid":"u","handle":54,"props":["Write"],'
        '"status":"NotReadable","value":null}'
    )
    assert isinstance(msg, Characteristic)
    assert msg.value is None


def test_error_and_end() -> None:
    assert parse_bridge_line(
        '{"type":"error","code":"device_not_found","message":"no such device"}'
    ) == BridgeError(code="device_not_found", message="no such device")
    assert parse_bridge_line('{"type":"end","ok":true}') == BridgeEnd(ok=True)


@pytest.mark.parametrize(
    ("line", "fragment"),
    [
        ("not json", "invalid JSON"),
        ("[1,2]", "object"),
        ('{"type":"bogus"}', "unknown message type"),
        (
            '{"type":"adv","ts":"t","address":"F8F005000001","rssi":"loud","name":"",'
            '"adv_type":"x","service_uuids":[],"manufacturer":[]}',
            "rssi",
        ),
        (
            '{"type":"char","service":"s","uuid":"u","handle":1,"props":[],"status":"Success",'
            '"value":"zz"}',
            "hex",
        ),
        ('{"type":"device","address":"F8F005000001","name":"x"}', "connection"),
    ],
)
def test_rejects_malformed(line: str, fragment: str) -> None:
    with pytest.raises(BridgeProtocolError, match=fragment):
        parse_bridge_line(line)


# <FILE>tests/test_fnc_parse_bridge_line.py</FILE> - <DESC>Contract tests for parsing helper JSON lines into DTOs.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
