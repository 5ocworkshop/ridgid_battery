# <FILE>src/ridgid_battery/fnc_parse_bridge_line.py</FILE> - <DESC>Parse and validate one helper JSON line into a contract DTO.</DESC>
# <VERS>VERSION: 0.2.0</VERS>
# <WCTX>Helper contract v2: parse write and notify JSON lines and accept schema 1 or 2.</WCTX>
# <CLOG>Added write and notify message parsing, SUPPORTED_SCHEMAS validation, and dispatch table.</CLOG>
import json
from collections.abc import Callable
from typing import Any

from ridgid_battery.dto_bridge import (
    SUPPORTED_SCHEMAS,
    Advertisement,
    BridgeEnd,
    BridgeError,
    BridgeMessage,
    Characteristic,
    DeviceInfo,
    Hello,
    ManufacturerData,
    NotifyPacket,
    WriteAck,
)
from ridgid_battery.errors import BridgeProtocolError


def _parse_hello(obj: dict[str, Any]) -> BridgeMessage:
    schema = _int(obj, "schema")
    if schema not in SUPPORTED_SCHEMAS:
        raise BridgeProtocolError(
            f"unsupported helper schema {schema} (expected one of {SUPPORTED_SCHEMAS}); "
            "rebuild the helper"
        )
    return Hello(schema=schema, helper=_str(obj, "helper"), version=_str(obj, "version"))


def _parse_adv(obj: dict[str, Any]) -> BridgeMessage:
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


def _parse_device(obj: dict[str, Any]) -> BridgeMessage:
    return DeviceInfo(
        address=_str(obj, "address"),
        name=_str(obj, "name"),
        connection=_str(obj, "connection"),
    )


def _parse_char(obj: dict[str, Any]) -> BridgeMessage:
    return Characteristic(
        service=_str(obj, "service"),
        uuid=_str(obj, "uuid"),
        handle=_int(obj, "handle"),
        props=tuple(_str_list(obj, "props")),
        status=_str(obj, "status"),
        value=None if obj.get("value") is None else _hex(obj, "value"),
    )


def _parse_write(obj: dict[str, Any]) -> BridgeMessage:
    return WriteAck(
        service=_str(obj, "service"),
        uuid=_str(obj, "uuid"),
        status=_str(obj, "status"),
        bytes_written=_int(obj, "bytes"),
    )


def _parse_notify(obj: dict[str, Any]) -> BridgeMessage:
    return NotifyPacket(
        ts=_str(obj, "ts"),
        uuid=_str(obj, "uuid"),
        value=_hex(obj, "value"),
    )


def _parse_error(obj: dict[str, Any]) -> BridgeMessage:
    return BridgeError(code=_str(obj, "code"), message=_str(obj, "message"))


def _parse_end(obj: dict[str, Any]) -> BridgeMessage:
    ok = obj.get("ok")
    if not isinstance(ok, bool):
        raise BridgeProtocolError("field 'ok' must be a boolean")
    return BridgeEnd(ok=ok)


_PARSERS: dict[str, Callable[[dict[str, Any]], BridgeMessage]] = {
    "hello": _parse_hello,
    "adv": _parse_adv,
    "device": _parse_device,
    "char": _parse_char,
    "write": _parse_write,
    "notify": _parse_notify,
    "error": _parse_error,
    "end": _parse_end,
}


def parse_bridge_line(line: str) -> BridgeMessage:
    """Parse one contract-v1/v2 line; raise BridgeProtocolError on any contract violation."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        raise BridgeProtocolError(f"invalid JSON from helper: {line[:120]!r}") from exc
    if not isinstance(obj, dict):
        raise BridgeProtocolError(f"helper line is not a JSON object: {line[:120]!r}")
    kind = obj.get("type")
    parser = _PARSERS.get(kind) if isinstance(kind, str) else None
    if parser is None:
        raise BridgeProtocolError(f"unknown message type {kind!r} from helper")
    return parser(obj)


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


# <FILE>src/ridgid_battery/fnc_parse_bridge_line.py</FILE> - <DESC>Parse and validate one helper JSON line into a contract DTO.</DESC>
# <VERS>END OF VERSION: 0.2.0</VERS>
