# <FILE>src/ridgid_battery/fnc_summarize_scan.py</FILE> - <DESC>Aggregate raw advertisements into one result per device.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created per-address aggregation with RIDGID detection and signal ordering.</CLOG>
from collections.abc import Iterable
from dataclasses import dataclass

from ridgid_battery.dto_bridge import Advertisement

RIDGID_SERVICE_UUID = "445f2252-f66d-4e4d-9ec6-8cf4ce917611"
RIDGID_NAME_PREFIX = "RIDGID"


@dataclass(frozen=True, slots=True)
class ScannedDevice:
    address: str
    name: str
    best_rssi: int
    last_rssi: int
    count: int
    first_seen: str
    last_seen: str
    adv_types: tuple[str, ...]
    service_uuids: tuple[str, ...]
    is_ridgid: bool


def summarize_scan(advs: Iterable[Advertisement], *, ridgid_only: bool) -> list[ScannedDevice]:
    """Merge advertisements per address; sort strongest signal first, then address."""
    groups: dict[str, list[Advertisement]] = {}
    for adv in advs:
        groups.setdefault(adv.address, []).append(adv)
    devices = [_merge(address, group) for address, group in groups.items()]
    if ridgid_only:
        devices = [d for d in devices if d.is_ridgid]
    return sorted(devices, key=lambda d: (-d.best_rssi, d.address))


def _merge(address: str, group: list[Advertisement]) -> ScannedDevice:
    names = [a.name for a in group if a.name]
    uuids = sorted({u.lower() for a in group for u in a.service_uuids})
    name = names[-1] if names else ""
    return ScannedDevice(
        address=address,
        name=name,
        best_rssi=max(a.rssi for a in group),
        last_rssi=group[-1].rssi,
        count=len(group),
        first_seen=group[0].ts,
        last_seen=group[-1].ts,
        adv_types=tuple(sorted({a.adv_type for a in group})),
        service_uuids=tuple(uuids),
        is_ridgid=name.upper().startswith(RIDGID_NAME_PREFIX) or RIDGID_SERVICE_UUID in uuids,
    )


# <FILE>src/ridgid_battery/fnc_summarize_scan.py</FILE> - <DESC>Aggregate raw advertisements into one result per device.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
