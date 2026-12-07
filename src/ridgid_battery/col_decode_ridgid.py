# <FILE>src/ridgid_battery/col_decode_ridgid.py</FILE> - <DESC>Pure decoders for RIDGID OCTANE BLE GATT characteristics per docs/PROTOCOL.md.</DESC>
# <VERS>VERSION: 0.4.0</VERS>
# <WCTX>Public repository cleanup: remove legacy app references and internal vendor field names.</WCTX>
# <CLOG>Standardized charge_taper_current field name and cleaned protocol docstrings and notes.</CLOG>
from datetime import UTC, date, datetime, timedelta

from ridgid_battery.dto_decoded import DecodedField, JsonScalar

CELLS = 5
MIN_SERIAL_LEN = 7
MAX_WEEK = 53
MAX_DOW = 7

MODEL_CAPACITY_AH: dict[str, int] = {
    "R8400806": 6,
    "R8400809": 9,
    "R8400803": 3,
    "R840088": 3,
}

# Display SoC voltage curve (5S Li-ion): strict `voltage_mV > threshold`
SOC_CURVE_5: tuple[tuple[int, str], ...] = (
    (20464, "FULL"),
    (20388, "90%"),
    (20284, "85%"),
    (20045, "80%"),
    (19769, "75%"),
    (19545, "70%"),
    (19244, "65%"),
    (19074, "60%"),
    (18880, "55%"),
    (18667, "50%"),
    (18439, "45%"),
    (18197, "40%"),
    (17913, "35%"),
    (17597, "30%"),
    (17417, "25%"),
    (16899, "20%"),
)

PACK_MODES: dict[int, str] = {
    1: "idle",
    2: "charging",
    3: "discharging",
    5: "protection_lockout",
    7: "defective",
}

PACK_STATUS_BITS: tuple[str, ...] = (
    "OVER_TEMP_SHUT_DOWN",
    "HIGH_TEMPERATURE_STORAGE_ALERT",
    "PACK_TOO_HOT_TO_CHARGE",
    "UNDER_TEMPERATURE_PROTECTION",
    "LOW_TEMPERATURE_STORAGE_ALERT",
    "PACK_TOO_COLD_TO_CHARGE",
    "RESERVED_1",
    "PACK_SOC_BELOW_10",
    "DEEP_DISCHARGE_ALERT",
    "UNDER_VOLTAGE_SHUTDOWN",
    "CHARGE_COMPLETE",
    "CELL_IMBALANCE",
    "SEVERE_CELL_IMBALANCE",
    "OVER_CURRENT_PROTECTION",
    "ASLEEP",
    "UNLOCK_LOAD_DETECTION_PROTECTION_LOCKOUT",
    "USER_LOCK_OUT",
    "OTHER_ERROR",
    "OTHER_FAILURE",
    "RESERVED_2",
    "TOTAL_USAGE_DURING_LOCK",
)

AUDIO_ALERT_BITS: tuple[str, ...] = (
    "BELOW_10_PERCENT",
    "LOCK_OUT",
    "NEEDS_CHARGE",
    "DONE_CHARGING",
    "DEEP_DISCHARGE",
    "LOST_BLUETOOTH",
    "BLUETOOTH_REESTABLISHED",
)

EDR_HIGH_PRIORITY_TYPES: frozenset[int] = frozenset(
    {0x001, 0x011, 0x200, 0x201, 0x21C, 0x21D, 0x21E}
)

COMMAND_NAMES: dict[int, str] = {
    0x00: "NO_COMMAND",
    0x01: "SET_NEW_PASSKEY",
    0x02: "USER_DEFINED_NAME",
    0x03: "USER_LOCKOUT",
    0x04: "PACK_STATUS_ALERTS",
    0x05: "LOCATE_BATTERY",
    0x06: "SYNC_RTC",
    0x07: "REQUEST_EDR_AMP_TRACE_RECORDS",
    0x08: "IS_PASSKEY_DEFINED",
}

COMMAND_RESPONSE_CODES: dict[int, str] = {
    0: "SUCCESS",
    1: "RESERVED",
    5: "FEATURE_NOT_SUPPORTED",
    6: "INVALID_RTC_VALUE",
    7: "INVALID_PASSKEY",
    8: "COMMAND_RECEIVED_MCU_NOTIFIED",
    10: "PASSKEY_IS_DEFINED",
    11: "PASSKEY_IS_NOT_DEFINED",
    0xFE: "FAILURE",
}


def _i8(b: bytes, i: int) -> int:
    return int.from_bytes(b[i : i + 1], "big", signed=True)


def _u16(b: bytes, i: int) -> int:
    return int.from_bytes(b[i : i + 2], "big")


def _i16(b: bytes, i: int) -> int:
    return int.from_bytes(b[i : i + 2], "big", signed=True)


def _u24_le(b: bytes, i: int) -> int:
    return b[i] | (b[i + 1] << 8) | (b[i + 2] << 16)


def _u32(b: bytes, i: int) -> int:
    return int.from_bytes(b[i : i + 4], "big")


def _i32(b: bytes, i: int) -> int:
    return int.from_bytes(b[i : i + 4], "big", signed=True)


def _iso(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _unexpected(raw: bytes, expected: str, key: str) -> list[DecodedField]:
    return [
        DecodedField(
            "unknown",
            key,
            key,
            raw.hex(),
            confidence="unknown",
            note=f"unexpected length {len(raw)} (expected {expected}); not decoded",
        )
    ]


def estimate_soc_label(voltage_mv: int) -> str:
    """Return the display SoC label for a pack voltage in mV."""
    for threshold, label in SOC_CURVE_5:
        if voltage_mv > threshold:
            return label
    return "Charge Now"


def parse_manufacture_date(pack_serial: str) -> str | None:
    """Derive YYYY-MM-DD manufacture date from pack serial (YY WW D at chars[2:7])."""
    if len(pack_serial) < MIN_SERIAL_LEN or not pack_serial[2:7].isdigit():
        return None
    year = 2000 + int(pack_serial[2:4])
    week = int(pack_serial[4:6])
    dow = int(pack_serial[6])
    if not (1 <= week <= MAX_WEEK and 1 <= dow <= MAX_DOW):
        return None
    jan1 = date(year, 1, 1)
    week1_sunday = jan1 - timedelta(days=(jan1.weekday() + 1) % 7)
    mfg = week1_sunday + timedelta(weeks=week - 1, days=dow - 1)
    return mfg.isoformat()


def decode_first_charge_date(raw: bytes) -> list[DecodedField]:
    """DATE_CHARGE (b075b9bb): u32 BE Unix seconds of first charge."""
    if len(raw) != 4:
        return _unexpected(raw, "4", "date_of_first_charge")
    return [
        DecodedField(
            "history", "date_of_first_charge", "First charged", _iso(_u32(raw, 0)), "", "high"
        )
    ]


def decode_current_state(raw: bytes) -> list[DecodedField]:
    """BATTERY_PACK_CURRENT_STATE (66b6ec62): 17-byte live telemetry."""
    if len(raw) != 17:
        return _unexpected(raw, "17", "current_state")
    temp_c = _i8(raw, 0)
    voltage_mv = _i16(raw, 1)
    amp_seconds = _i32(raw, 3)
    leds = _i8(raw, 7)
    total_seconds = _i32(raw, 8)
    measured_current = _i32(raw, 12)
    taper_current = raw[16]
    return [
        DecodedField("status", "temperature_c", "Temperature", temp_c, "°C", "high"),
        DecodedField("pack", "pack_voltage_v", "Pack voltage", voltage_mv / 1000, "V", "high"),
        DecodedField(
            "pack",
            "soc_estimate",
            "Estimated SoC",
            estimate_soc_label(voltage_mv),
            "",
            "high",
            "from pack voltage curve",
        ),
        DecodedField("pack", "fuel_gauge_leds", "Fuel gauge LEDs", leds, "/ 4", "high"),
        DecodedField(
            "history",
            "total_amp_hours",
            "Cumulative charge",
            round(amp_seconds / 3600, 2),
            "Ah",
            "high",
            f"{amp_seconds} A·s",
        ),
        DecodedField(
            "history",
            "total_hours_used",
            "Total hours used",
            round(total_seconds / 3600, 2),
            "h",
            "high",
            f"{total_seconds} s",
        ),
        DecodedField(
            "status",
            "measured_current",
            "Measured current",
            measured_current,
            "mA",
            "high",
            "signed 32-bit; confirmed mA under live load",
        ),
        DecodedField(
            "status",
            "charge_taper_current",
            "Charge taper current",
            taper_current,
            "",
            "high",
            "CC >= 240, CV < 240",
        ),
    ]


def decode_discharge_cycles(raw: bytes) -> list[DecodedField]:
    """TOTAL_DISCHARGE_CYCLES_ON_PACK (e4f26ee3): u32 BE cycles + 5 x u16 BE pack mV samples."""
    if len(raw) != 4 + CELLS * 2:
        return _unexpected(raw, str(4 + CELLS * 2), "discharge_cycles")
    samples: list[JsonScalar] = [_u16(raw, 4 + i * 2) / 1000 for i in range(CELLS)]
    return [
        DecodedField(
            "history",
            "discharge_cycles",
            "Discharge cycles",
            _u32(raw, 0),
            "",
            "medium",
            "recorded discharge cycle counter",
        ),
        DecodedField("pack", "pack_samples_v", "Pack voltage samples", samples, "V", "medium"),
    ]


def decode_shutdown_and_cycles(raw: bytes) -> list[DecodedField]:
    """VOLTAGE_CURRENT_TEMPERATURE_SHUT_DOWN (f9d8f84e): 7x u16 counters + i16 BE charge cycles."""
    if len(raw) != 16:
        return _unexpected(raw, "16", "shutdown_and_cycles")
    counters: list[JsonScalar] = [_u16(raw, i * 2) for i in range(7)]
    return [
        DecodedField(
            "history", "total_charge_cycles", "Total charge cycles", _i16(raw, 14), "", "high"
        ),
        DecodedField(
            "history",
            "shutdown_counters",
            "Shutdown counters (raw u16)",
            counters,
            "",
            "low",
            "7 x u16 event counters (inferred)",
        ),
    ]


def _decode_cell_records(
    raw: bytes, *, prefix: str, label_kind: str, note: str
) -> list[DecodedField]:
    if len(raw) != CELLS * 6:
        return _unexpected(raw, str(CELLS * 6), f"cell_{prefix}_voltages")
    mv = [_u16(raw, i * 6) for i in range(CELLS)]
    fields = [
        DecodedField(
            "cells",
            f"cell_{i + 1}_{prefix}_v",
            f"Cell {i + 1} {label_kind}",
            v / 1000,
            "V",
            "medium",
            note if i == 0 else "",
        )
        for i, v in enumerate(mv)
    ]
    fields.append(
        DecodedField(
            "cells",
            f"cell_{prefix}_spread_mv",
            f"Cell {prefix} spread (max - min)",
            max(mv) - min(mv),
            "mV",
            "medium",
        )
    )
    if prefix == "max":
        fields.append(
            DecodedField(
                "cells",
                "cell_max_sum_v",
                "Sum of max-charge cells",
                round(sum(mv) / 1000, 3),
                "V",
                "medium",
            )
        )
    ts = [_u32(raw, i * 6 + 2) for i in range(CELLS)]
    lo_ts, hi_ts = min(ts), max(ts)
    ts_value = _iso(lo_ts) if lo_ts == hi_ts else f"{_iso(lo_ts)} .. {_iso(hi_ts)}"
    ts_note = "" if lo_ts == hi_ts else "per-cell peak timestamps differ"
    fields.append(
        DecodedField(
            "cells",
            f"cell_{prefix}_timestamp",
            f"Cell {prefix} record timestamp",
            ts_value,
            "",
            "low",
            ts_note,
        )
    )
    return fields


def decode_max_cell_voltages(raw: bytes) -> list[DecodedField]:
    """MAXIMUM_CELL_VOLTAGE_CHARGE (087c88a6): 5x (u16 BE mV, u32 BE Unix s); not live cells."""
    return _decode_cell_records(
        raw,
        prefix="max",
        label_kind="max voltage (charge)",
        note="recorded peak charge voltage (not live)",
    )


def decode_min_cell_voltages(raw: bytes) -> list[DecodedField]:
    """MINIMUM_CELL_VOLTAGE_DISCHARGE (cd0447e8): 5x (u16 BE mV, u32 BE Unix s)."""
    return _decode_cell_records(
        raw,
        prefix="min",
        label_kind="min voltage (discharge)",
        note="recorded min discharge voltage (not live)",
    )


def decode_pack_temp_extremes(raw: bytes) -> list[DecodedField]:
    """MINIMUM_PACK_TEMPERATURE (bb22501e): (i8 min C, u32 ts, i8 max C, u32 ts, u32 lastCharged)."""
    if len(raw) != 14:
        return _unexpected(raw, "14", "pack_temp_extremes")
    return [
        DecodedField("history", "last_charged", "Last charged", _iso(_u32(raw, 10)), "", "high"),
        DecodedField(
            "history",
            "min_pack_temp_c",
            "Min pack temperature",
            _i8(raw, 0),
            "°C",
            "medium",
            f"at {_iso(_u32(raw, 1))} (inferred)",
        ),
        DecodedField(
            "history",
            "max_pack_temp_c",
            "Max pack temperature",
            _i8(raw, 5),
            "°C",
            "medium",
            f"at {_iso(_u32(raw, 6))} (inferred)",
        ),
    ]


def decode_time_between_charges(raw: bytes) -> list[DecodedField]:
    """TIME_BETWEEN_CHARGES (48aef074): 3x u32 BE (durations inferred across live captures)."""
    if len(raw) != 12:
        return _unexpected(raw, "12", "time_between_charges")
    max_gap_s = _u32(raw, 0)
    charge_ts = _u32(raw, 4)
    total_gap_s = _u32(raw, 8)
    return [
        DecodedField(
            "history",
            "tbc_timestamp",
            "Last charge start (inferred)",
            _iso(charge_ts),
            "",
            "medium",
            "precedes last_charged by charge duration",
        ),
        DecodedField(
            "history",
            "tbc_max_gap_days",
            "Max gap between charges",
            round(max_gap_s / 86400, 1),
            "d",
            "low",
            f"{max_gap_s} s (inferred)",
        ),
        DecodedField(
            "history",
            "tbc_cumulative_days",
            "Cumulative time between charges",
            round(total_gap_s / 86400, 1),
            "d",
            "low",
            f"{total_gap_s} s (inferred)",
        ),
    ]


def decode_octane_tool_info(raw: bytes) -> list[DecodedField]:
    """5a11c2c8: 40-byte null-padded ASCII last OCTANE tool record (e.g. 0|0|R860443)."""
    text = raw.split(b"\x00", 1)[0].decode("utf-8", errors="replace").strip()
    if not text:
        return [
            DecodedField(
                "history",
                "last_octane_tool",
                "Last OCTANE tool",
                "none",
                "",
                "medium",
                "all zero — no OCTANE tool recorded",
            )
        ]
    parts = [p.strip() for p in text.split("|")]
    model = parts[-1] if len(parts) >= 2 and parts[-1] else text
    note = f"raw {text} (recorded OCTANE tool ID)"
    return [
        DecodedField("history", "last_octane_tool", "Last OCTANE tool", model, "", "medium", note)
    ]


def _unpack_edr_header(raw: bytes, prefix: str, label: str) -> list[DecodedField]:
    record_num = ((raw[2] & 0x3F) << 16) | (raw[1] << 8) | raw[0]
    msg_type = (raw[3] << 2) | (raw[2] >> 6)
    hp_note = "high-priority" if msg_type in EDR_HIGH_PRIORITY_TYPES else ""
    return [
        DecodedField(
            "history", f"{prefix}_record_number", f"{label} record number", record_num, "", "high"
        ),
        DecodedField(
            "history",
            f"{prefix}_message_type",
            f"{label} message type",
            f"0x{msg_type:03x}",
            "",
            "high",
            hp_note,
        ),
    ]


def decode_edr_record(raw: bytes) -> list[DecodedField]:
    """EDR_DATA (d3bbe6b2): 1-byte 0x00 when idle, else 4-byte record header + payload."""
    if raw == b"\x00":
        return [
            DecodedField(
                "history",
                "edr_status",
                "EDR record",
                "idle",
                "",
                "high",
                "no EDR record buffered",
            )
        ]
    if len(raw) < 4:
        return _unexpected(raw, "1 or >=4", "edr_record")
    return _unpack_edr_header(raw, "edr", "EDR")


def decode_amp_trace(raw: bytes) -> list[DecodedField]:
    """AMP_TRACE_DATA (283a0cc8): 1-byte 0x00 when idle, else 4-byte stream header + payload."""
    if raw == b"\x00":
        return [
            DecodedField(
                "status",
                "amp_trace_status",
                "Amp trace",
                "idle",
                "",
                "high",
                "no active amp-trace stream",
            )
        ]
    if len(raw) < 4:
        return _unexpected(raw, "1 or >=4", "amp_trace")
    return _unpack_edr_header(raw, "amp_trace", "Amp trace")


def decode_pack_mode_and_status(raw: bytes, captured: datetime) -> list[DecodedField]:
    """PACK_MODE_AND_PACK_STATUS (997b6eca): byte0 nibbles + u24 LE flags + u32 BE RTC."""
    if len(raw) != 8:
        return _unexpected(raw, "8", "pack_mode_and_status")
    lock_nibble = (raw[0] >> 4) & 0x0F
    mode_code = raw[0] & 0x0F
    mode_name = PACK_MODES.get(mode_code, "unknown")
    flags = _u24_le(raw, 1)
    active_flags: list[JsonScalar] = [
        name for bit, name in enumerate(PACK_STATUS_BITS) if (flags >> bit) & 1
    ]
    epoch = _u32(raw, 4)
    return [
        DecodedField("status", "pack_mode", "Pack mode", f"{mode_name} ({mode_code})", "", "high"),
        DecodedField("status", "charging", "Charging", mode_code == 2, "", "high"),
        DecodedField(
            "status",
            "pack_lock_nibble",
            "Lock type nibble (status)",
            lock_nibble,
            "",
            "high",
            "high nibble of byte 0",
        ),
        DecodedField(
            "status",
            "pack_status_flags",
            "Pack status flags",
            active_flags if active_flags else "none",
            "",
            "high",
            f"0x{flags:06x}",
        ),
        DecodedField("clock", "battery_clock", "Battery clock (UTC)", _iso(epoch), "", "high"),
        DecodedField(
            "clock",
            "battery_clock_offset_s",
            "Battery clock minus host clock",
            epoch - int(captured.timestamp()),
            "s",
            "high",
            "pack RTC minus host UTC",
        ),
    ]


def _parse_lock_type(b1: int, b2: int) -> str:
    if b1 == 1 and b2 == 1:
        return "MANUAL"
    if b1 == 2 and b2 == 1:
        return "PROXIMITY"
    if b1 == 3:
        return "DELAYED"
    if b1 == 4:
        return "SCHEDULED"
    return "NONE"


def decode_alerts_and_lockout(raw: bytes) -> list[DecodedField]:
    """PACK_STATUS_ALERTS_AND_USER_LOCK_OUT (1d9e930a): audio-alert mask + user lock type."""
    if len(raw) < 3:
        return _unexpected(raw, ">=3", "alerts_and_lockout")
    alert_mask = raw[0]
    alerts: list[JsonScalar] = [
        name for bit, name in enumerate(AUDIO_ALERT_BITS) if (alert_mask >> bit) & 1
    ]
    return [
        DecodedField(
            "status", "lock_type", "User lock type", _parse_lock_type(raw[1], raw[2]), "", "high"
        ),
        DecodedField(
            "status",
            "audio_alerts",
            "Audio alerts enabled",
            alerts if alerts else "none",
            "",
            "high",
            f"0x{alert_mask:02x}",
        ),
    ]


def decode_custom_device_name(raw: bytes) -> list[DecodedField]:
    """CUSTOM_DEVICE_NAME (91ed7987): null-trimmed UTF-8."""
    text = raw.decode("utf-8", errors="replace").strip("\x00")
    return [DecodedField("identity", "custom_device_name", "Custom device name", text, "", "high")]


def decode_command_response(raw: bytes) -> list[DecodedField]:
    """RETURN_VALUE_COMMAND_AND_PARAMETERS (57d52fe9): opcode + status bytes."""
    if len(raw) < 2:
        return _unexpected(raw, ">=2", "command_response")
    opcode = raw[0]
    cmd_name = COMMAND_NAMES.get(opcode, "UNKNOWN")
    s1 = COMMAND_RESPONSE_CODES.get(raw[1], f"0x{raw[1]:02x}")
    s2 = COMMAND_RESPONSE_CODES.get(raw[2], f"0x{raw[2]:02x}") if len(raw) >= 3 else s1
    status = s1 if s1 == s2 else f"{s1} / {s2}"
    return [
        DecodedField(
            "control",
            "last_command",
            "Last command opcode",
            f"{cmd_name} (0x{opcode:02x})",
            "",
            "high",
        ),
        DecodedField("control", "last_command_status", "Last command status", status, "", "high"),
    ]


def decode_raw_unknown(raw: bytes) -> list[DecodedField]:
    note = "all zero (unset?)" if raw and not any(raw) else ""
    return [DecodedField("unknown", "raw", "Undecoded", raw.hex(), "", "unknown", note)]


# <FILE>src/ridgid_battery/col_decode_ridgid.py</FILE> - <DESC>Pure decoders for RIDGID OCTANE BLE GATT characteristics per docs/PROTOCOL.md.</DESC>
# <VERS>END OF VERSION: 0.4.0</VERS>
