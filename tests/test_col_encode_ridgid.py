# <FILE>tests/test_col_encode_ridgid.py</FILE> - <DESC>Unit tests for all RIDGID OCTANE GATT command encoders and input validators.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>GATT write/control slice (docs/PROTOCOL.md section 6).</WCTX>
# <CLOG>Added unit tests for passkey parsing, unprotected commands, protected commands, 20-byte weekly schedule bit-packing, and validation errors.</CLOG>
import pytest

from ridgid_battery import col_encode_ridgid as enc


def test_parse_passkey_empty_ascii_hex_and_errors() -> None:
    assert enc.parse_passkey(None) == bytes(8)
    assert enc.parse_passkey("") == bytes(8)
    assert enc.parse_passkey("12345678") == b"12345678"
    assert enc.parse_passkey("hex:0102030405060708") == bytes.fromhex("0102030405060708")
    with pytest.raises(ValueError, match="8 bytes"):
        enc.parse_passkey("short")
    with pytest.raises(ValueError, match="8 bytes"):
        enc.parse_passkey("hex:0102")


def test_unprotected_commands() -> None:
    assert enc.encode_check_passkey() == bytes([0x08]) + bytes(8)

    renamed = enc.encode_rename("Shop Pack 1")
    assert len(renamed) == 24
    assert renamed[0] == 0x02
    assert renamed[1:9] == bytes(8)
    assert renamed[9:] == b"Shop Pack 1\x00\x00\x00\x00"
    with pytest.raises(ValueError, match="15"):
        enc.encode_rename("1234567890123456")

    edr = enc.encode_request_edr("edr-priority", start_record=0x123456)
    assert edr == bytes([0x07]) + bytes(8) + bytes([0x01, 0x12, 0x34, 0x56])
    amp = enc.encode_request_edr("amp-traces", start_record=0)
    assert amp == bytes([0x07]) + bytes(8) + bytes([0x04, 0x00, 0x00, 0x00])
    with pytest.raises(ValueError, match="unknown"):
        enc.encode_request_edr("bogus")


def test_safe_protected_commands() -> None:
    pk = b"ABCDEFGH"
    assert enc.encode_locate("both", pk) == bytes([0x05]) + pk + bytes([0x03])
    assert enc.encode_locate("off", bytes(8)) == bytes([0x05]) + bytes(8) + bytes([0x00])
    with pytest.raises(ValueError, match="locate"):
        enc.encode_locate("explode", pk)

    rtc = enc.encode_sync_rtc(0x6B171D43, pk)
    assert rtc == bytes([0x06]) + pk + bytes.fromhex("6b171d43")

    alerts = enc.encode_audio_alerts(["BELOW_10_PERCENT", "DONE_CHARGING"], pk)
    assert alerts == bytes([0x04]) + pk + bytes([0x09])
    assert enc.encode_audio_alerts([], pk) == bytes([0x04]) + pk + bytes([0x00])
    with pytest.raises(ValueError, match="unknown alert"):
        enc.encode_audio_alerts(["NOT_AN_ALERT"], pk)


def test_passkey_and_lock_commands() -> None:
    old_pk = bytes(8)
    new_pk = b"87654321"
    assert enc.encode_set_passkey(old_pk, new_pk) == bytes([0x01]) + old_pk + new_pk
    assert enc.encode_set_passkey(new_pk, bytes(8)) == bytes([0x01]) + new_pk + bytes(8)

    assert enc.encode_unlock(new_pk) == bytes([0x03]) + new_pk + bytes([0x01, 0x00])
    assert enc.encode_manual_lock(new_pk) == bytes([0x03]) + new_pk + bytes([0x01, 0x01])
    assert enc.encode_proximity_lock(new_pk) == bytes([0x03]) + new_pk + bytes([0x02, 0x01])
    assert enc.encode_delayed_lock(0x6B172000, new_pk) == (
        bytes([0x03]) + new_pk + bytes([0x03]) + bytes.fromhex("6b172000")
    )


def test_scheduled_lock_bit_packing() -> None:
    pk = b"11111111"
    # Single day Monday (1), UTC lock 08:00 (half-hour 16), unlock 17:30 (half-hour 35)
    frame = enc.encode_scheduled_lock(["mon"], "08:00", "17:30", pk)
    assert len(frame) == 30
    assert frame[0] == 0x03
    assert frame[1:9] == pk
    assert frame[9] == 0x04
    # Verify exact 20-byte bit-packing matches docs/PROTOCOL.md algorithm:
    # rule1: rev(bin(1,2))="10" + rev(bin(1,3))="100" + rev(bin(16,6))="000010" = "10100000010"
    # rule2: rev(bin(2,2))="01" + rev(bin(1,3))="100" + rev(bin(35,6))="110001" = "01100110001"
    bits = ("10100000010" + "01100110001").ljust(160, "0")[::-1]
    chunks = [bits[i * 8 : (i + 1) * 8] for i in range(20)][::-1]
    expected_20 = bytes(int(c, 2) for c in chunks)
    assert frame[10:] == expected_20
    with pytest.raises(ValueError, match="day"):
        enc.encode_scheduled_lock([], "08:00", "17:30", pk)
    with pytest.raises(ValueError, match="30-minute"):
        enc.encode_scheduled_lock(["mon"], "08:15", "17:30", pk)


# <FILE>tests/test_col_encode_ridgid.py</FILE> - <DESC>Unit tests for all RIDGID OCTANE GATT command encoders and input validators.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
