# <FILE>tests/test_fnc_decode_snapshot.py</FILE> - <DESC>Tests for decoding a whole real snapshot with no silently dropped characteristics.</DESC>
# <VERS>VERSION: 0.3.1</VERS>
# <WCTX>Public repository cleanup: anonymize sample serial numbers in tests.</WCTX>
# <CLOG>Replaced real pack serial in manufacture-date test with anonymized placeholder.</CLOG>
from dataclasses import replace
from datetime import UTC, datetime

from ridgid_battery.dto_bridge import Characteristic
from ridgid_battery.fnc_decode_snapshot import decode_snapshot
from tests.fakes import fixture_snapshot

CAPTURED = datetime(2026, 12, 7, 19, 7, 0, tzinfo=UTC)


def test_every_characteristic_is_represented() -> None:
    snap = fixture_snapshot()
    fields = decode_snapshot(snap, CAPTURED)
    assert {f.uuid for f in fields} == {c.uuid for c in snap.characteristics}
    assert all(f.raw_hex is not None or f.key == "command_channel" for f in fields)
    assert all(f.confidence != "unknown" for f in fields)


def test_identity_fields() -> None:
    by_key = {f.key: f for f in decode_snapshot(fixture_snapshot(), CAPTURED)}
    assert by_key["model"].value == "R8400806"
    assert by_key["rated_capacity_ah"].value == 6
    assert by_key["manufacturer"].value == "RIDGID"
    assert by_key["firmware"].value == "02.00.07"
    assert by_key["board_serial"].value == "100000000AA1"
    assert by_key["pack_serial_dis"].value == "CS00000N000001"
    assert by_key["cell_3_max_v"].value == 4.172
    assert by_key["total_charge_cycles"].value == 34
    assert by_key["total_hours_used"].value == 324.73
    assert by_key["pack_mode"].value == "idle (1)"
    assert by_key["lock_type"].value == "NONE"
    assert by_key["gap_appearance"].value == "Unknown (0x0000)"
    assert by_key["last_octane_tool"].value == "none"
    assert by_key["command_channel"].note.startswith("write-only")


def test_dis_manufacture_date_decoded_when_valid() -> None:
    snap = fixture_snapshot()
    chars = tuple(
        replace(c, value=b"100000000AA1|CS18321N000001")
        if c.uuid == "00002a25-0000-1000-8000-00805f9b34fb"
        else c
        for c in snap.characteristics
    )
    by_key = {f.key: f for f in decode_snapshot(replace(snap, characteristics=chars), CAPTURED)}
    assert by_key["manufacture_date"].value == "2018-08-05"
    assert by_key["manufacture_date"].confidence == "high"


def test_octane_tool_characteristic_decoded_when_present() -> None:
    snap = fixture_snapshot()
    chars = tuple(
        replace(c, value=b"0|0|R860443" + bytes(29))
        if c.uuid == "5a11c2c8-06df-4054-8912-9120d527c5e5"
        else c
        for c in snap.characteristics
    )
    by_key = {f.key: f for f in decode_snapshot(replace(snap, characteristics=chars), CAPTURED)}
    assert by_key["last_octane_tool"].value == "R860443"
    assert by_key["last_octane_tool"].confidence == "medium"


def test_unknown_uuid_is_kept_as_raw() -> None:
    snap = fixture_snapshot()
    extra = Characteristic(
        service="s",
        uuid="deadbeef-0000-0000-0000-000000000000",
        handle=99,
        props=("Read",),
        status="Success",
        value=b"\x01\x02",
    )
    fields = decode_snapshot(
        replace(snap, characteristics=(*snap.characteristics, extra)), CAPTURED
    )
    [unk] = [f for f in fields if f.uuid == extra.uuid]
    assert unk.confidence == "unknown"
    assert unk.raw_hex == "0102"


def test_failed_read_is_reported_not_dropped() -> None:
    snap = fixture_snapshot()
    failed = replace(snap.characteristics[-1], status="ProtocolError", value=None)
    fields = decode_snapshot(replace(snap, characteristics=(failed,)), CAPTURED)
    [f] = fields
    assert "ProtocolError" in f.note
    assert f.value is None


# <FILE>tests/test_fnc_decode_snapshot.py</FILE> - <DESC>Tests for decoding a whole real snapshot with no silently dropped characteristics.</DESC>
# <VERS>END OF VERSION: 0.3.1</VERS>
