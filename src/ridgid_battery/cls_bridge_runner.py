# <FILE>src/ridgid_battery/cls_bridge_runner.py</FILE> - <DESC>Run the Windows BLE helper and turn its contract output into DTOs or typed errors.</DESC>
# <VERS>VERSION: 0.2.0</VERS>
# <WCTX>Helper contract v2: add GATT write transport method.</WCTX>
# <CLOG>Added BridgeRunner.write returning WriteResult with ack, notifications, and optional fallback response read.</CLOG>
import logging
import subprocess
import time
from pathlib import Path

from ridgid_battery.dto_bridge import (
    Advertisement,
    BridgeEnd,
    BridgeError,
    BridgeMessage,
    Characteristic,
    DeviceInfo,
    Hello,
    NotifyPacket,
    Snapshot,
    WriteAck,
    WriteResult,
)
from ridgid_battery.errors import (
    BridgeProtocolError,
    DeviceNotFoundError,
    GattError,
    HelperBuildError,
    HelperTimeoutError,
    RadioUnavailableError,
    RidgidBatteryError,
)
from ridgid_battery.fnc_parse_bridge_line import parse_bridge_line

log = logging.getLogger(__name__)

_ERROR_MAP: dict[str, type[RidgidBatteryError]] = {
    "device_not_found": DeviceNotFoundError,
    "radio_unavailable": RadioUnavailableError,
    "gatt_failed": GattError,
}


class BridgeRunner:
    """Invokes the helper executable; each call is one short-lived process."""

    def __init__(self, exe: Path, *, grace_s: float = 20.0) -> None:
        self._exe = exe
        self._grace_s = grace_s

    def scan(self, *, seconds: int) -> list[Advertisement]:
        messages = self._run(
            ["scan", "--seconds", str(seconds)], deadline_s=seconds + self._grace_s
        )
        return [m for m in messages if isinstance(m, Advertisement)]

    def read(self, address: str, *, timeout_ms: int = 15000) -> Snapshot:
        args = ["read", "--address", address, "--timeout-ms", str(timeout_ms)]
        messages = self._run(args, deadline_s=timeout_ms / 1000 * 3 + self._grace_s)
        devices = [m for m in messages if isinstance(m, DeviceInfo)]
        if len(devices) != 1:
            raise BridgeProtocolError(f"read produced {len(devices)} device lines (expected 1)")
        chars = tuple(m for m in messages if isinstance(m, Characteristic))
        return Snapshot(device=devices[0], characteristics=chars)

    def write(
        self,
        address: str,
        *,
        service: str,
        char: str,
        value: bytes,
        handshake: bytes | None = None,
        notify_char: str | None = None,
        notify_wait_ms: int = 2000,
        notify_max: int = 2,
        response_char: str | None = None,
        timeout_ms: int = 15000,
    ) -> WriteResult:
        args = [
            "write",
            "--address",
            address,
            "--service",
            service,
            "--char",
            char,
            "--value",
            value.hex(),
            "--notify-wait-ms",
            str(notify_wait_ms),
            "--notify-max",
            str(notify_max),
            "--timeout-ms",
            str(timeout_ms),
        ]
        if handshake:
            args.extend(["--handshake", handshake.hex()])
        if notify_char is not None:
            args.extend(["--notify-char", notify_char])
        if response_char is not None:
            args.extend(["--response-char", response_char])
        deadline = (timeout_ms * 3 + notify_wait_ms) / 1000 + self._grace_s
        messages = self._run(args, deadline_s=deadline)
        devices = [m for m in messages if isinstance(m, DeviceInfo)]
        acks = [m for m in messages if isinstance(m, WriteAck)]
        if len(devices) != 1 or len(acks) != 1:
            raise BridgeProtocolError(
                f"write produced {len(devices)} device and {len(acks)} write lines (expected 1 each)"
            )
        notifications = tuple(m for m in messages if isinstance(m, NotifyPacket))
        chars = [m for m in messages if isinstance(m, Characteristic)]
        return WriteResult(
            device=devices[0],
            ack=acks[0],
            notifications=notifications,
            response_char=chars[-1] if chars else None,
        )

    def _run(self, args: list[str], *, deadline_s: float) -> list[BridgeMessage]:
        started = time.monotonic()
        log.debug("helper start exe=%s args=%s deadline_s=%.1f", self._exe, args, deadline_s)
        try:
            proc = subprocess.run(
                [str(self._exe), *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=deadline_s,
                check=False,
            )
        except FileNotFoundError as exc:
            raise HelperBuildError(
                f"helper not found at {self._exe}; run `ridgid-battery build-helper`"
            ) from exc
        except PermissionError as exc:
            raise HelperBuildError(f"helper at {self._exe} is not executable: {exc}") from exc
        except subprocess.TimeoutExpired as exc:
            raise HelperTimeoutError(
                f"helper {args[0]} did not finish within {deadline_s:.0f}s (killed)"
            ) from exc
        elapsed = time.monotonic() - started
        log.debug("helper exit rc=%s elapsed_s=%.2f", proc.returncode, elapsed)
        return self._validate(
            [ln for ln in proc.stdout.splitlines() if ln.strip()], proc.returncode, proc.stderr
        )

    @staticmethod
    def _validate(lines: list[str], returncode: int, stderr: str) -> list[BridgeMessage]:
        stderr_tail = stderr.strip()[-500:]
        messages = [parse_bridge_line(ln) for ln in lines]
        if not messages or not isinstance(messages[0], Hello):
            raise BridgeProtocolError(
                f"helper did not start with a hello line (rc={returncode}); stderr: {stderr_tail}"
            )
        for msg in messages:
            if isinstance(msg, BridgeError):
                exc_type = _ERROR_MAP.get(msg.code, BridgeProtocolError)
                raise exc_type(f"{msg.message} [helper code={msg.code}]")
        if not isinstance(messages[-1], BridgeEnd) or returncode != 0:
            raise BridgeProtocolError(
                f"helper ended without success (rc={returncode}); stderr: {stderr_tail}"
            )
        return messages[1:-1]


# <FILE>src/ridgid_battery/cls_bridge_runner.py</FILE> - <DESC>Run the Windows BLE helper and turn its contract output into DTOs or typed errors.</DESC>
# <VERS>END OF VERSION: 0.2.0</VERS>
