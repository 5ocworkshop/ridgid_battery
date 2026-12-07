# <FILE>src/ridgid_battery/col_encode_ridgid.py</FILE> - <DESC>Pure command-packet encoders and validators for RIDGID 18V OCTANE GATT control commands.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>GATT write/control slice (docs/PROTOCOL.md section 6).</WCTX>
# <CLOG>Implemented pure encoders for all 9 command opcodes, passkey validation, audio alert mask, and 20-byte weekly lock schedule bit-packing.</CLOG>
from collections.abc import Iterable

from ridgid_battery.col_decode_ridgid import AUDIO_ALERT_BITS

RIDGID_SERVICE_UUID = "445f2252-f66d-4e4d-9ec6-8cf4ce917611"
COMMAND_CHAR_UUID = "e50a1b8a-dddd-4b88-a75d-54d24d69efa4"
RESPONSE_CHAR_UUID = "57d52fe9-6558-4052-a7fe-54f5371bf3e1"
EDR_CHAR_UUID = "d3bbe6b2-92e0-4554-8fc8-e62ff62d5616"
AMP_TRACE_CHAR_UUID = "283a0cc8-fbaf-4e31-8ddc-3a7e5ebae10e"

HANDSHAKE_BYTES = bytes.fromhex("0048455920524944474944")
PASSKEY_LEN = 8
MAX_CUSTOM_NAME_BYTES = 15
SCHEDULE_BITS = 160
HALF_HOURS_PER_DAY = 48

LOCATE_MODES: dict[str, int] = {
    "off": 0,
    "audio": 1,
    "visual": 2,
    "both": 3,
}

EDR_KINDS: dict[str, tuple[int, str]] = {
    "edr-priority": (1, EDR_CHAR_UUID),
    "edr-non-priority": (2, EDR_CHAR_UUID),
    "last-amp-trace": (3, AMP_TRACE_CHAR_UUID),
    "amp-traces": (4, AMP_TRACE_CHAR_UUID),
}

WEEKDAYS: dict[str, int] = {
    "sun": 0,
    "sunday": 0,
    "mon": 1,
    "monday": 1,
    "tue": 2,
    "tuesday": 2,
    "wed": 3,
    "wednesday": 3,
    "thu": 4,
    "thursday": 4,
    "fri": 5,
    "friday": 5,
    "sat": 6,
    "saturday": 6,
}

_ALERT_INDEX: dict[str, int] = {name: i for i, name in enumerate(AUDIO_ALERT_BITS)}


def parse_passkey(raw: str | None) -> bytes:
    """Parse an optional 8-byte passkey (empty/None -> 8 zero bytes, 'hex:...' or 8-byte UTF-8)."""
    if raw is None or raw == "":
        return bytes(PASSKEY_LEN)
    if raw.lower().startswith("hex:"):
        try:
            data = bytes.fromhex(raw[4:])
        except ValueError as exc:
            raise ValueError(f"invalid hex passkey: {raw!r}") from exc
    else:
        data = raw.encode("utf-8")
    if len(data) != PASSKEY_LEN:
        raise ValueError(
            f"passkey must be exactly {PASSKEY_LEN} bytes (got {len(data)}); "
            "use 8 ASCII characters or 'hex:<16 hex chars>'"
        )
    return data


def _require_passkey_bytes(passkey: bytes) -> bytes:
    if len(passkey) != PASSKEY_LEN:
        raise ValueError(f"passkey must be exactly {PASSKEY_LEN} bytes (got {len(passkey)})")
    return passkey


def encode_check_passkey() -> bytes:
    """IS_PASSKEY_DEFINED (0x08): query whether a passkey is set on the pack."""
    return bytes([0x08]) + bytes(PASSKEY_LEN)


def encode_rename(name: str) -> bytes:
    """USER_DEFINED_NAME (0x02): UTF-8 name, max 15 bytes, null-padded to 15 bytes."""
    encoded = name.encode("utf-8")
    if not encoded or len(encoded) > MAX_CUSTOM_NAME_BYTES:
        raise ValueError(
            f"battery name must be 1..{MAX_CUSTOM_NAME_BYTES} UTF-8 bytes (got {len(encoded)})"
        )
    padded = encoded.ljust(MAX_CUSTOM_NAME_BYTES, b"\x00")
    return bytes([0x02]) + bytes(PASSKEY_LEN) + padded


def encode_request_edr(kind: str, start_record: int = 0) -> bytes:
    """REQUEST_EDR_AMP_TRACE_RECORDS (0x07): subcmd (1..4) + u24 BE starting record."""
    if kind not in EDR_KINDS:
        opts = ", ".join(EDR_KINDS)
        raise ValueError(f"unknown EDR request kind {kind!r} (expected one of: {opts})")
    if not 0 <= start_record <= 0xFFFFFF:
        raise ValueError(f"start_record must fit in 24 bits (0..16777215), got {start_record}")
    subcmd, _ = EDR_KINDS[kind]
    rec_bytes = start_record.to_bytes(4, "big")[1:4]
    return bytes([0x07]) + bytes(PASSKEY_LEN) + bytes([subcmd]) + rec_bytes


def encode_locate(mode: str, passkey: bytes) -> bytes:
    """LOCATE_BATTERY (0x05): off (0), audio (1), visual (2), or both (3)."""
    key = mode.lower()
    if key not in LOCATE_MODES:
        opts = ", ".join(LOCATE_MODES)
        raise ValueError(f"invalid locate mode {mode!r} (expected one of: {opts})")
    return bytes([0x05]) + _require_passkey_bytes(passkey) + bytes([LOCATE_MODES[key]])


def encode_sync_rtc(epoch_s: int, passkey: bytes) -> bytes:
    """SYNC_RTC (0x06): u32 BE UTC Unix timestamp."""
    if not 0 <= epoch_s <= 0xFFFFFFFF:
        raise ValueError(f"epoch_s must be an unsigned 32-bit Unix timestamp, got {epoch_s}")
    return bytes([0x06]) + _require_passkey_bytes(passkey) + epoch_s.to_bytes(4, "big")


def encode_audio_alerts(alert_names: Iterable[str], passkey: bytes) -> bytes:
    """PACK_STATUS_ALERTS (0x04): 7-bit audio-alert enable mask."""
    mask = 0
    for raw in alert_names:
        key = raw.strip().upper()
        if key not in _ALERT_INDEX:
            opts = ", ".join(AUDIO_ALERT_BITS)
            raise ValueError(f"unknown alert name {raw!r} (expected one of: {opts})")
        mask |= 1 << _ALERT_INDEX[key]
    return bytes([0x04]) + _require_passkey_bytes(passkey) + bytes([mask])


def encode_set_passkey(old_passkey: bytes, new_passkey: bytes) -> bytes:
    """SET_NEW_PASSKEY (0x01): change or clear (all-zero new_passkey) pack passkey."""
    return bytes([0x01]) + _require_passkey_bytes(old_passkey) + _require_passkey_bytes(new_passkey)


def encode_unlock(passkey: bytes) -> bytes:
    """USER_LOCKOUT (0x03): disable any active lock (manual_lock_unlock=1, disable=0)."""
    return bytes([0x03]) + _require_passkey_bytes(passkey) + bytes([0x01, 0x00])


def encode_manual_lock(passkey: bytes) -> bytes:
    """USER_LOCKOUT (0x03): enable manual lock (manual_lock_unlock=1, enable=1)."""
    return bytes([0x03]) + _require_passkey_bytes(passkey) + bytes([0x01, 0x01])


def encode_proximity_lock(passkey: bytes) -> bytes:
    """USER_LOCKOUT (0x03): enable proximity lock (proximity_lock=2, enable=1)."""
    return bytes([0x03]) + _require_passkey_bytes(passkey) + bytes([0x02, 0x01])


def encode_delayed_lock(epoch_s: int, passkey: bytes) -> bytes:
    """USER_LOCKOUT (0x03): enable delayed lock at u32 BE UTC Unix timestamp."""
    if not 0 <= epoch_s <= 0xFFFFFFFF:
        raise ValueError(f"epoch_s must be an unsigned 32-bit Unix timestamp, got {epoch_s}")
    return (
        bytes([0x03]) + _require_passkey_bytes(passkey) + bytes([0x03]) + epoch_s.to_bytes(4, "big")
    )


def _parse_half_hour(hhmm: str) -> int:
    parts = hhmm.strip().split(":")
    if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
        raise ValueError(f"time must be HH:MM (got {hhmm!r})")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and minute in (0, 30)):
        raise ValueError(f"schedule time must be on a 30-minute boundary (00 or 30), got {hhmm!r}")
    return hour * 2 + (minute // 30)


def _to_utc_half_hour(local_hh: int, tz_offset_min: int) -> tuple[int, int]:
    if tz_offset_min % 30 != 0:
        raise ValueError(f"tz_offset_min must be a multiple of 30 minutes (got {tz_offset_min})")
    utc_hh = local_hh - (tz_offset_min // 30)
    if utc_hh >= HALF_HOURS_PER_DAY:
        return utc_hh - HALF_HOURS_PER_DAY, 1
    if utc_hh < 0:
        return utc_hh + HALF_HOURS_PER_DAY, -1
    return utc_hh, 0


def _rule_bits(action: int, day: int, utc_hh: int) -> str:
    act = f"{action:02b}"[-2:][::-1]
    d = f"{day:03b}"[-3:][::-1]
    hh = f"{utc_hh:06b}"[-6:][::-1]
    return act + d + hh


def encode_scheduled_lock(
    days: Iterable[str],
    lock_hhmm: str,
    unlock_hhmm: str,
    passkey: bytes,
    *,
    tz_offset_min: int = 0,
) -> bytes:
    """USER_LOCKOUT (0x03): 20-byte bit-packed weekly lock/unlock schedule."""
    day_nums: list[int] = []
    for raw in days:
        key = raw.strip().lower()
        if key not in WEEKDAYS:
            raise ValueError(f"invalid weekday {raw!r} (use sun..sat)")
        num = WEEKDAYS[key]
        if num not in day_nums:
            day_nums.append(num)
    if not day_nums:
        raise ValueError("scheduled lock requires at least one weekday")
    lock_hh, lock_off = _to_utc_half_hour(_parse_half_hour(lock_hhmm), tz_offset_min)
    unlock_hh, unlock_off = _to_utc_half_hour(_parse_half_hour(unlock_hhmm), tz_offset_min)

    rules: list[str] = []
    for day in sorted(day_nums):
        for action, hh, off in ((1, lock_hh, lock_off), (2, unlock_hh, unlock_off)):
            adj = day + off
            if adj == -1:
                adj = 7
            elif adj == 8:
                adj = 0
            rules.append(_rule_bits(action, adj, hh))
    bits = "".join(rules).ljust(SCHEDULE_BITS, "0")[::-1]
    chunks = [bits[i * 8 : (i + 1) * 8] for i in range(20)][::-1]
    schedule_20 = bytes(int(chunk, 2) for chunk in chunks)
    return bytes([0x03]) + _require_passkey_bytes(passkey) + bytes([0x04]) + schedule_20


# <FILE>src/ridgid_battery/col_encode_ridgid.py</FILE> - <DESC>Pure command-packet encoders and validators for RIDGID 18V OCTANE GATT control commands.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
