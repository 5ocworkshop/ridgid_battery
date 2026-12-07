# <FILE>tests/test_col_decode_ridgid.py</FILE> - <DESC>Tests pinning RIDGID custom-characteristic decoders to the BLE GATT protocol spec and captured bytes.</DESC>
# <VERS>VERSION: 0.4.0</VERS>
# <WCTX>Public repository cleanup: remove legacy app references and internal vendor field names.</WCTX>
# <CLOG>Updated taper current field assertions, anonymized sample serial, and cleaned comments.</CLOG>
from datetime import UTC, datetime

from ridgid_battery import col_decode_ridgid as d
from ridgid_battery.dto_decoded import DecodedField

CAPTURED = datetime(2026, 12, 7, 19, 7, 0, tzinfo=UTC)


def _by_key(fields: list[DecodedField]) -> dict[str, DecodedField]:
    return {f.key: f for f in fields}


def test_current_state_full_block() -> None:
    raw = bytes.fromhex("16509a0006f23f040011d6850000000002")
    f = _by_key(d.decode_current_state(raw))
    assert f["temperature_c"].value == 22
    assert f["temperature_c"].confidence == "high"
    assert f["pack_voltage_v"].value == 20.634
    assert f["pack_voltage_v"].confidence == "high"
    assert f["soc_estimate"].value == "FULL"
    assert f["soc_estimate"].confidence == "high"
    assert f["fuel_gauge_leds"].value == 4
    assert f["total_amp_hours"].value == 126.45
    assert f["total_hours_used"].value == 324.73
    assert f["measured_current"].value == 0
    assert f["measured_current"].unit == "mA"
    assert f["charge_taper_current"].value == 2


def test_current_state_signed_temp_current_and_unsigned_taper() -> None:
    # temp=-5 C (0xfb), voltage=18668 mV (0x48ec -> 50%), amp_s=3600, leds=2, secs=7200,
    # measured_current=-1500 (0xfffffa24), charge_taper_current=240 (0xf0)
    raw = bytes.fromhex("fb48ec00000e100200001c20fffffa24f0")
    f = _by_key(d.decode_current_state(raw))
    assert f["temperature_c"].value == -5
    assert f["soc_estimate"].value == "50%"
    assert f["measured_current"].value == -1500
    assert f["charge_taper_current"].value == 240


def test_soc_curve_boundaries() -> None:
    assert d.estimate_soc_label(20465) == "FULL"
    assert d.estimate_soc_label(20464) == "90%"
    assert d.estimate_soc_label(18668) == "50%"
    assert d.estimate_soc_label(18667) == "45%"
    assert d.estimate_soc_label(16900) == "20%"
    assert d.estimate_soc_label(16899) == "Charge Now"


def test_pack_mode_status_flags_le24_and_clock() -> None:
    f = _by_key(d.decode_pack_mode_and_status(bytes.fromhex("110000006b171d43"), CAPTURED))
    assert f["pack_mode"].value == "idle (1)"
    assert f["pack_mode"].confidence == "high"
    assert f["charging"].value is False
    assert f["pack_lock_nibble"].value == 1
    assert f["pack_status_flags"].value == "none"
    assert f["battery_clock"].value == "2026-12-07T20:55:31Z"
    assert f["battery_clock"].confidence == "high"
    assert f["battery_clock_offset_s"].value == 6511

    # Mode 2 (charging), lock nibble 0, 24-bit LE flags:
    # bit 0 (OVER_TEMP_SHUT_DOWN) | bit 10 (CHARGE_COMPLETE) | bit 16 (USER_LOCK_OUT)
    # = 0x010401 -> LE bytes 01 04 01
    g = _by_key(d.decode_pack_mode_and_status(bytes.fromhex("020104016b171d43"), CAPTURED))
    assert g["pack_mode"].value == "charging (2)"
    assert g["charging"].value is True
    assert g["pack_status_flags"].value == [
        "OVER_TEMP_SHUT_DOWN",
        "CHARGE_COMPLETE",
        "USER_LOCK_OUT",
    ]


def test_alerts_and_lockout() -> None:
    f = _by_key(d.decode_alerts_and_lockout(bytes(22)))
    assert f["lock_type"].value == "NONE"
    assert f["lock_type"].confidence == "high"
    assert f["audio_alerts"].value == "none"

    # alerts = bit 0 + bit 3 (0x09), manual lock enabled (1, 1)
    g = _by_key(d.decode_alerts_and_lockout(bytes([0x09, 1, 1]) + bytes(19)))
    assert g["lock_type"].value == "MANUAL"
    assert g["audio_alerts"].value == ["BELOW_10_PERCENT", "DONE_CHARGING"]

    # manual lock disabled (1, 0) -> NONE
    h = _by_key(d.decode_alerts_and_lockout(bytes([0x00, 1, 0])))
    assert h["lock_type"].value == "NONE"

    # delayed (3) and scheduled (4) ignore byte 2
    assert _by_key(d.decode_alerts_and_lockout(bytes([0, 3, 0])))["lock_type"].value == "DELAYED"
    assert _by_key(d.decode_alerts_and_lockout(bytes([0, 4, 0])))["lock_type"].value == "SCHEDULED"


def test_shutdown_and_charge_cycles() -> None:
    raw = bytes.fromhex("000c0000000000000000000000030022")
    f = _by_key(d.decode_shutdown_and_cycles(raw))
    assert f["total_charge_cycles"].value == 34
    assert f["total_charge_cycles"].confidence == "high"
    assert f["shutdown_counters"].value == [12, 0, 0, 0, 0, 0, 3]
    assert f["shutdown_counters"].confidence == "low"


def test_max_and_min_cell_voltages() -> None:
    raw_max = bytes.fromhex("104e65115bcf104c65115bcf104c65115bcf105565115bcf105265115bcf")
    f = _by_key(d.decode_max_cell_voltages(raw_max))
    assert [f[f"cell_{i}_max_v"].value for i in range(1, 6)] == [4.174, 4.172, 4.172, 4.181, 4.178]
    assert f["cell_1_max_v"].unit == "V"
    assert f["cell_1_max_v"].confidence == "medium"
    assert f["cell_max_spread_mv"].value == 9
    assert f["cell_max_sum_v"].value == 20.877
    assert f["cell_max_timestamp"].value == "2023-09-25T10:07:11Z"

    raw_min = bytes.fromhex("085665115bcf088a65115bcf08c965115bcf088e65115bcf06fc65115bcf")
    g = _by_key(d.decode_min_cell_voltages(raw_min))
    assert [g[f"cell_{i}_min_v"].value for i in range(1, 6)] == [2.134, 2.186, 2.249, 2.19, 1.788]
    assert g["cell_min_spread_mv"].value == 461
    assert g["cell_1_min_v"].confidence == "medium"

    # Pack 2 real bytes where cell 5 peaked later than cells 1-4
    raw_diff = bytes.fromhex("104c626f2649104b626f26491047626f26491051626f2649104c6393d384")
    h = _by_key(d.decode_max_cell_voltages(raw_diff))
    assert h["cell_max_timestamp"].value == "2022-05-02T00:31:05Z .. 2022-12-10T00:32:04Z"


def test_wrong_length_falls_back_to_unparsed() -> None:
    [field] = d.decode_max_cell_voltages(b"\x10\x4e")
    assert field.confidence == "unknown"
    assert "unexpected length" in field.note


def test_discharge_cycles_and_pack_samples() -> None:
    f = _by_key(d.decode_discharge_cycles(bytes.fromhex("0000001e509150c150fa51265132")))
    assert f["discharge_cycles"].value == 30
    assert f["discharge_cycles"].confidence == "medium"
    assert f["pack_samples_v"].value == [20.625, 20.673, 20.73, 20.774, 20.786]


def test_first_charge_date_and_pack_temp_extremes() -> None:
    [first] = d.decode_first_charge_date(bytes.fromhex("5cb22806"))
    assert first.key == "date_of_first_charge"
    assert first.value == "2019-04-13T18:18:46Z"
    assert first.confidence == "high"

    f = _by_key(d.decode_pack_temp_extremes(bytes.fromhex("0565115bcf3265115bcf6af35a6a")))
    assert f["last_charged"].value == "2026-11-10T17:54:50Z"
    assert f["last_charged"].confidence == "high"
    assert f["min_pack_temp_c"].value == 5
    assert f["max_pack_temp_c"].value == 50


def test_time_between_charges() -> None:
    g = _by_key(d.decode_time_between_charges(bytes.fromhex("06662f176af34bf50e3b44d8")))
    assert g["tbc_timestamp"].value == "2026-11-10T16:53:09Z"
    assert g["tbc_max_gap_days"].value == 1242.6
    assert g["tbc_max_gap_days"].unit == "d"
    assert "107360023 s" in g["tbc_max_gap_days"].note
    assert g["tbc_cumulative_days"].value == 2763.5
    assert g["tbc_cumulative_days"].unit == "d"
    assert "238765272 s" in g["tbc_cumulative_days"].note


def test_octane_tool_info() -> None:
    [empty] = d.decode_octane_tool_info(bytes(40))
    assert empty.key == "last_octane_tool"
    assert empty.value == "none"
    assert empty.confidence == "medium"

    raw_tool = b"0|0|R860443" + bytes(29)
    [tool] = d.decode_octane_tool_info(raw_tool)
    assert tool.key == "last_octane_tool"
    assert tool.value == "R860443"
    assert "0|0|R860443" in tool.note
    assert tool.confidence == "medium"

    [plain] = d.decode_octane_tool_info(b"R860052\x00\x00")
    assert plain.value == "R860052"


def test_edr_and_amp_trace() -> None:
    raw_edr = bytes.fromhex("c312c08210201023102081c412008310281020001879")
    f = _by_key(d.decode_edr_record(raw_edr))
    assert f["edr_record_number"].value == 4803
    assert f["edr_record_number"].confidence == "high"
    assert f["edr_message_type"].value == "0x20b"
    assert f["edr_message_type"].note == ""

    # High-priority message type 0x200 -> b3=0x80, b2 upper 2 bits = 0b00; recordNumber=1 -> b0=1
    hp = _by_key(d.decode_edr_record(bytes([0x01, 0x00, 0x00, 0x80])))
    assert hp["edr_record_number"].value == 1
    assert hp["edr_message_type"].value == "0x200"
    assert "high-priority" in hp["edr_message_type"].note

    [edr_idle] = d.decode_edr_record(b"\x00")
    assert edr_idle.key == "edr_status"
    assert edr_idle.value == "idle"
    assert edr_idle.confidence == "high"

    [idle] = d.decode_amp_trace(b"\x00")
    assert idle.key == "amp_trace_status"
    assert idle.value == "idle"
    assert idle.confidence == "high"


def test_command_response_and_custom_device_name() -> None:
    f = _by_key(d.decode_command_response(bytes.fromhex("0200000000000000000000")))
    assert f["last_command"].value == "USER_DEFINED_NAME (0x02)"
    assert f["last_command_status"].value == "SUCCESS"
    assert f["last_command_status"].confidence == "high"

    err = _by_key(d.decode_command_response(bytes([0x06, 0x07, 0xFE])))
    assert err["last_command"].value == "SYNC_RTC (0x06)"
    assert err["last_command_status"].value == "INVALID_PASSKEY / FAILURE"

    [name] = d.decode_custom_device_name(b"\x00CS00000N000001\x00")
    assert name.key == "custom_device_name"
    assert name.value == "CS00000N000001"
    assert name.confidence == "high"


def test_manufacture_date_from_pack_serial() -> None:
    assert d.parse_manufacture_date("CS18321N000001") == "2018-08-05"
    assert d.parse_manufacture_date("CS00000N000001") is None
    assert d.parse_manufacture_date("short") is None


def test_raw_unknown_marks_all_zero() -> None:
    [field] = d.decode_raw_unknown(bytes(40))
    assert field.confidence == "unknown"
    assert "all zero" in field.note
    assert field.value == "00" * 40


# <FILE>tests/test_col_decode_ridgid.py</FILE> - <DESC>Tests pinning RIDGID custom-characteristic decoders to the BLE GATT protocol spec and captured bytes.</DESC>
# <VERS>END OF VERSION: 0.4.0</VERS>
