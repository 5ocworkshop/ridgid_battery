# <FILE>src/rigid_battery/dto_bridge.py</FILE> - <DESC>Boundary DTOs mirroring helper JSON-lines contract v1.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan) and slice 2 (read).</WCTX>
# <CLOG>Created immutable DTOs for every v1 message type plus the Snapshot aggregate.</CLOG>
from dataclasses import dataclass

SCHEMA_VERSION = 1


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
class BridgeError:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class BridgeEnd:
    ok: bool


type BridgeMessage = Hello | Advertisement | DeviceInfo | Characteristic | BridgeError | BridgeEnd


@dataclass(frozen=True, slots=True)
class Snapshot:
    """One complete GATT read of a device, in helper emission (handle) order."""

    device: DeviceInfo
    characteristics: tuple[Characteristic, ...]


# <FILE>src/rigid_battery/dto_bridge.py</FILE> - <DESC>Boundary DTOs mirroring helper JSON-lines contract v1.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
