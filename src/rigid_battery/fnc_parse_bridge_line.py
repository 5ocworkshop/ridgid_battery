# <FILE>src/rigid_battery/fnc_parse_bridge_line.py</FILE> - <DESC>Parse and validate one helper JSON line into a contract DTO.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan): helper contract v1 consumer side.</WCTX>
# <CLOG>Created strict v1 parser; unknown types and bad field types raise BridgeProtocolError.</CLOG>
import json
from typing import Any

from rigid_battery.dto_bridge import (
    SCHEMA_VERSION,
    Advertisement,
    BridgeEnd,
    BridgeError,
    BridgeMessage,
    Characteristic,
    DeviceInfo,
    Hello,
    ManufacturerData,
)
from rigid_battery.errors import BridgeProtocolError


def parse_bridge_line(line: str) -> BridgeMessage:
    """Parse one contract-v1 line; raise BridgeProtocolError on any contract violation."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        raise BridgeProtocolError(f"invalid JSON from helper: {line[:120]!r}") from exc
    if not isinstance(obj, dict):
        raise BridgeProtocolError(f"helper line is not a JSON object: {line[:120]!r}")
    kind = obj.get("type")
    match kind:
        case "hello":
            schema = _int(obj, "schema")
            if schema != SCHEMA_VERSION:
                raise BridgeProtocolError(
                    f"unsupported helper schema {schema} (expected {SCHEMA_VERSION}); "
                    "rebuild the helper"
                )
            return Hello(schema=schema, helper=_str(obj, "helper"), version=_str(obj, "version"))
        case "adv":
            return Advertisement(
                ts=_str(obj, "ts"),
                address=_str(obj, "address"),
                rssi=_int(obj, "rssi"),
                name=_str(obj, "name"),
                adv_type=_str(obj, "adv_type"),
                service_uuids=tuple(_str_list(obj, "service_uuids")),
                manufacturer=tuple(
                    ManufacturerData(company=_int(m, "company"), data=_hex(m, "data"))
                    for m in _obj_list(obj, "manufacturer")
                ),
            )
        case "device":
            return DeviceInfo(
                address=_str(obj, "address"),
                name=_str(obj, "name"),
                connection=_str(obj, "connection"),
            )
        case "char":
            return Characteristic(
                service=_str(obj, "service"),
                uuid=_str(obj, "uuid"),
                handle=_int(obj, "handle"),
                props=tuple(_str_list(obj, "props")),
                status=_str(obj, "status"),
                value=None if obj.get("value") is None else _hex(obj, "value"),
            )
        case "error":
            return BridgeError(code=_str(obj, "code"), message=_str(obj, "message"))
        case "end":
            ok = obj.get("ok")
            if not isinstance(ok, bool):
                raise BridgeProtocolError("field 'ok' must be a boolean")
            return BridgeEnd(ok=ok)
        case _:
            raise BridgeProtocolError(f"unknown message type {kind!r} from helper")


def _field(obj: dict[str, Any], key: str) -> Any:
    if key not in obj:
        raise BridgeProtocolError(f"missing field {key!r} in {obj.get('type')!r} message")
    return obj[key]


def _str(obj: dict[str, Any], key: str) -> str:
    value = _field(obj, key)
    if not isinstance(value, str):
        raise BridgeProtocolError(f"field {key!r} must be a string, got {value!r}")
    return value


def _int(obj: dict[str, Any], key: str) -> int:
    value = _field(obj, key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise BridgeProtocolError(f"field {key!r} must be an integer, got {value!r}")
    return value


def _str_list(obj: dict[str, Any], key: str) -> list[str]:
    value = _field(obj, key)
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise BridgeProtocolError(f"field {key!r} must be a list of strings")
    return value


def _obj_list(obj: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = _field(obj, key)
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise BridgeProtocolError(f"field {key!r} must be a list of objects")
    return value


def _hex(obj: dict[str, Any], key: str) -> bytes:
    text = _str(obj, key)
    try:
        return bytes.fromhex(text)
    except ValueError as exc:
        raise BridgeProtocolError(f"field {key!r} is not valid hex: {text[:40]!r}") from exc


# <FILE>src/rigid_battery/fnc_parse_bridge_line.py</FILE> - <DESC>Parse and validate one helper JSON line into a contract DTO.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
