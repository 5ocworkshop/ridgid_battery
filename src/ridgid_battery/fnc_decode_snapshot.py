# <FILE>src/ridgid_battery/fnc_decode_snapshot.py</FILE> - <DESC>Decode every characteristic of a snapshot into labelled fields; never drops one.</DESC>
# <VERS>VERSION: 0.3.0</VERS>
# <WCTX>Two-pack protocol decoding (5a11c2c8 OCTANE tool and 00002a01 GAP appearance).</WCTX>
# <CLOG>Added decoders for GAP appearance (00002a01) and OCTANE tool info (5a11c2c8) so all 24 pack characteristics decode cleanly.</CLOG>
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from ridgid_battery import col_decode_ridgid as r
from ridgid_battery.dto_bridge import Characteristic, Snapshot
from ridgid_battery.dto_decoded import DecodedField

type Decoder = Callable[[bytes, datetime], list[DecodedField]]

COMMAND_UUID = "e50a1b8a-dddd-4b88-a75d-54d24d69efa4"


def _text(key: str, label: str) -> Decoder:
    def decode(raw: bytes, _captured: datetime) -> list[DecodedField]:
        text = raw.split(b"\x00", 1)[0].decode("utf-8", errors="replace")
        return [DecodedField("identity", key, label, text, "", "high")]

    return decode


def _model_string(raw: bytes, _captured: datetime) -> list[DecodedField]:
    model = raw.split(b"\x00", 1)[0].decode("utf-8", errors="replace")
    fields = [DecodedField("identity", "model", "Model", model, "", "high")]
    capacity = r.MODEL_CAPACITY_AH.get(model)
    if capacity is not None:
        fields.append(
            DecodedField("identity", "rated_capacity_ah", "Rated capacity", capacity, "Ah", "high")
        )
    return fields


def _serial_string(raw: bytes, _captured: datetime) -> list[DecodedField]:
    text = raw.decode("utf-8", errors="replace")
    board, _, pack = text.partition("|")
    fields = [DecodedField("identity", "board_serial", "Serial number", board, "", "high")]
    if pack:
        fields.append(
            DecodedField("identity", "pack_serial_dis", "Pack serial (from DIS)", pack, "", "high")
        )
        mfg = r.parse_manufacture_date(pack)
        if mfg is not None:
            fields.append(
                DecodedField("identity", "manufacture_date", "Manufacture date", mfg, "", "high")
            )
    return fields


def _gap_appearance(raw: bytes, _captured: datetime) -> list[DecodedField]:
    if len(raw) != 2:
        return r.decode_raw_unknown(raw)
    code = int.from_bytes(raw, "little")
    label = "Unknown (0x0000)" if code == 0 else f"0x{code:04x}"
    return [DecodedField("identity", "gap_appearance", "GAP appearance", label, "", "high")]


def _plain(fn: Callable[[bytes], list[DecodedField]]) -> Decoder:
    return lambda raw, _captured: fn(raw)


def _std(short: str) -> str:
    return f"0000{short}-0000-1000-8000-00805f9b34fb"


DECODERS: dict[str, Decoder] = {
    _std("2a00"): _text("device_name", "Device name"),
    _std("2a01"): _gap_appearance,
    _std("2a29"): _text("manufacturer", "Manufacturer"),
    _std("2a24"): _model_string,
    _std("2a25"): _serial_string,
    _std("2a27"): _text("hardware_rev", "Hardware revision"),
    _std("2a26"): _text("firmware", "Firmware revision"),
    _std("2a28"): _text("software_rev", "Software revision"),
    "b075b9bb-096b-467d-bf81-406f62e24a5e": _plain(r.decode_first_charge_date),
    "66b6ec62-eede-447c-8442-75ae2e98b8a9": _plain(r.decode_current_state),
    "e4f26ee3-3d05-4777-af27-5d05ca93d204": _plain(r.decode_discharge_cycles),
    "f9d8f84e-97fd-4783-bdc9-2dd15d63a3cd": _plain(r.decode_shutdown_and_cycles),
    "087c88a6-5b4e-4593-ae51-ec317a0f8aa7": _plain(r.decode_max_cell_voltages),
    "cd0447e8-370a-4aa8-aa3a-94358df891c3": _plain(r.decode_min_cell_voltages),
    "bb22501e-18e6-4f9d-bcb4-24c327cf5a78": _plain(r.decode_pack_temp_extremes),
    "5a11c2c8-06df-4054-8912-9120d527c5e5": _plain(r.decode_octane_tool_info),
    "d3bbe6b2-92e0-4554-8fc8-e62ff62d5616": _plain(r.decode_edr_record),
    "283a0cc8-fbaf-4e31-8ddc-3a7e5ebae10e": _plain(r.decode_amp_trace),
    "48aef074-4f9a-49c4-991a-298f489eeea1": _plain(r.decode_time_between_charges),
    "997b6eca-111f-47e1-978f-c2f04e2f3e91": r.decode_pack_mode_and_status,
    "1d9e930a-3e4e-4852-b5c5-3a8cb5f9b86b": _plain(r.decode_alerts_and_lockout),
    "91ed7987-f6f0-4084-81a2-f4d9728ec61b": _plain(r.decode_custom_device_name),
    "57d52fe9-6558-4052-a7fe-54f5371bf3e1": _plain(r.decode_command_response),
}


def decode_snapshot(snapshot: Snapshot, captured: datetime) -> list[DecodedField]:
    """Return decoded fields in characteristic (handle) order; every characteristic appears."""
    out: list[DecodedField] = []
    for char in snapshot.characteristics:
        out.extend(replace(f, uuid=char.uuid, raw_hex=_raw(char)) for f in _decode(char, captured))
    return out


def _raw(char: Characteristic) -> str | None:
    return None if char.value is None else char.value.hex()


def _decode(char: Characteristic, captured: datetime) -> list[DecodedField]:
    if char.uuid == COMMAND_UUID:
        return [
            DecodedField(
                "control",
                "command_channel",
                "Command channel",
                None,
                "",
                "high",
                "write-only (COMMAND_PASSKEY); never written by this tool.",
            )
        ]
    if char.value is None:
        return [
            DecodedField(
                "unknown",
                "unread",
                f"Characteristic {char.uuid[:8]}",
                None,
                "",
                "unknown",
                f"not read: status {char.status}",
            )
        ]
    decoder = DECODERS.get(char.uuid)
    if decoder is None:
        return r.decode_raw_unknown(char.value)
    return decoder(char.value, captured)


# <FILE>src/ridgid_battery/fnc_decode_snapshot.py</FILE> - <DESC>Decode every characteristic of a snapshot into labelled fields; never drops one.</DESC>
# <VERS>END OF VERSION: 0.3.0</VERS>
