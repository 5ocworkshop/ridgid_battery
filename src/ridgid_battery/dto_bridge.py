# <FILE>src/ridgid_battery/dto_bridge.py</FILE> - <DESC>Boundary DTOs mirroring helper JSON-lines contract v1/v2.</DESC>
# <VERS>VERSION: 0.2.0</VERS>
# <WCTX>Helper contract v2: add write acknowledgment, notification packet, and WriteResult DTOs.</WCTX>
# <CLOG>Added SUPPORTED_SCHEMAS (1, 2), WriteAck, NotifyPacket, and WriteResult immutable DTOs.</CLOG>
from dataclasses import dataclass

SCHEMA_VERSION = 2
SUPPORTED_SCHEMAS: tuple[int, ...] = (1, 2)


@dataclass(frozen=True, slots=True)
class Hello:
    schema: int
    helper: str
    version: str


@dataclass(frozen=True, slots=True)
class ManufacturerData:
    company: int
    data: bytes


@dataclass(frozen=True, slots=True)
class Advertisement:
    ts: str
    address: str
    rssi: int
    name: str
    adv_type: str
    service_uuids: tuple[str, ...]
    manufacturer: tuple[ManufacturerData, ...]


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    address: str
    name: str
    connection: str


@dataclass(frozen=True, slots=True)
class Characteristic:
    service: str
    uuid: str
    handle: int
    props: tuple[str, ...]
    status: str
    value: bytes | None


@dataclass(frozen=True, slots=True)
class WriteAck:
    service: str
    uuid: str
    status: str
    bytes_written: int


@dataclass(frozen=True, slots=True)
class NotifyPacket:
    ts: str
    uuid: str
    value: bytes


@dataclass(frozen=True, slots=True)
class BridgeError:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class BridgeEnd:
    ok: bool


type BridgeMessage = (
    Hello
    | Advertisement
    | DeviceInfo
    | Characteristic
    | WriteAck
    | NotifyPacket
    | BridgeError
    | BridgeEnd
)


@dataclass(frozen=True, slots=True)
class Snapshot:
    """One complete GATT read of a device, in helper emission (handle) order."""

    device: DeviceInfo
    characteristics: tuple[Characteristic, ...]


@dataclass(frozen=True, slots=True)
class WriteResult:
    """Result of one GATT write plus any captured notifications and optional fallback read."""

    device: DeviceInfo
    ack: WriteAck
    notifications: tuple[NotifyPacket, ...]
    response_char: Characteristic | None


# <FILE>src/ridgid_battery/dto_bridge.py</FILE> - <DESC>Boundary DTOs mirroring helper JSON-lines contract v1/v2.</DESC>
# <VERS>END OF VERSION: 0.2.0</VERS>
