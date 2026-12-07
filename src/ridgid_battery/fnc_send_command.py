# <FILE>src/ridgid_battery/fnc_send_command.py</FILE> - <DESC>Send an encoded RIDGID GATT command through BridgeRunner and decode the pack response.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>GATT write/control slice (helper contract v2).</WCTX>
# <CLOG>Created send_command and request_edr_records with notification capture, fallback response read, and CommandOutcome DTO.</CLOG>
from dataclasses import dataclass

from ridgid_battery.cls_bridge_runner import BridgeRunner
from ridgid_battery.col_decode_ridgid import (
    decode_amp_trace,
    decode_command_response,
    decode_edr_record,
)
from ridgid_battery.col_encode_ridgid import (
    COMMAND_CHAR_UUID,
    EDR_CHAR_UUID,
    EDR_KINDS,
    HANDSHAKE_BYTES,
    RESPONSE_CHAR_UUID,
    RIDGID_SERVICE_UUID,
    encode_request_edr,
)
from ridgid_battery.dto_decoded import DecodedField

_OK_STATUSES: frozenset[str] = frozenset(
    {
        "SUCCESS",
        "COMMAND_RECEIVED_MCU_NOTIFIED",
        "PASSKEY_IS_DEFINED",
        "PASSKEY_IS_NOT_DEFINED",
    }
)


@dataclass(frozen=True, slots=True)
class CommandOutcome:
    command: str
    status: str
    ok: bool
    response_hex: str
    notifications: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EdrRecordPacket:
    ts: str
    raw_hex: str
    fields: tuple[DecodedField, ...]


def send_command(
    runner: BridgeRunner,
    address: str,
    payload: bytes,
    *,
    handshake: bool = True,
    notify_wait_ms: int = 2000,
    timeout_ms: int = 15000,
) -> CommandOutcome:
    """Write a command payload to COMMAND_PASSKEY and decode the response characteristic."""
    result = runner.write(
        address,
        service=RIDGID_SERVICE_UUID,
        char=COMMAND_CHAR_UUID,
        value=payload,
        handshake=HANDSHAKE_BYTES if handshake else None,
        notify_char=RESPONSE_CHAR_UUID,
        notify_wait_ms=notify_wait_ms,
        notify_max=2,
        response_char=RESPONSE_CHAR_UUID,
        timeout_ms=timeout_ms,
    )
    resp_bytes: bytes | None = None
    if result.notifications:
        resp_bytes = result.notifications[-1].value
    elif result.response_char is not None and result.response_char.value is not None:
        resp_bytes = result.response_char.value

    if resp_bytes is None or len(resp_bytes) < 2:
        return CommandOutcome(
            command=f"0x{payload[0]:02x}",
            status="NO_RESPONSE",
            ok=False,
            response_hex="" if resp_bytes is None else resp_bytes.hex(),
            notifications=tuple(n.value.hex() for n in result.notifications),
        )
    decoded = {f.key: str(f.value) for f in decode_command_response(resp_bytes)}
    cmd = decoded.get("last_command", f"0x{resp_bytes[0]:02x}")
    status = decoded.get("last_command_status", "UNKNOWN")
    parts = [p.strip() for p in status.split("/")]
    ok = all(p in _OK_STATUSES for p in parts)
    return CommandOutcome(
        command=cmd,
        status=status,
        ok=ok,
        response_hex=resp_bytes.hex(),
        notifications=tuple(n.value.hex() for n in result.notifications),
    )


def request_edr_records(
    runner: BridgeRunner,
    address: str,
    kind: str,
    *,
    start_record: int = 0,
    notify_wait_ms: int = 4000,
    timeout_ms: int = 15000,
) -> list[EdrRecordPacket]:
    """Request EDR or amp-trace notification packets and decode each packet header."""
    payload = encode_request_edr(kind, start_record=start_record)
    _, stream_uuid = EDR_KINDS[kind]
    result = runner.write(
        address,
        service=RIDGID_SERVICE_UUID,
        char=COMMAND_CHAR_UUID,
        value=payload,
        handshake=HANDSHAKE_BYTES,
        notify_char=stream_uuid,
        notify_wait_ms=notify_wait_ms,
        notify_max=0,
        response_char=None,
        timeout_ms=timeout_ms,
    )
    decoder = decode_edr_record if stream_uuid == EDR_CHAR_UUID else decode_amp_trace
    return [
        EdrRecordPacket(
            ts=n.ts,
            raw_hex=n.value.hex(),
            fields=tuple(decoder(n.value)),
        )
        for n in result.notifications
    ]


# <FILE>src/ridgid_battery/fnc_send_command.py</FILE> - <DESC>Send an encoded RIDGID GATT command through BridgeRunner and decode the pack response.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
