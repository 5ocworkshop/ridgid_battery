# <FILE>tests/test_fnc_summarize_scan.py</FILE> - <DESC>Tests for aggregating advertisements into per-device scan results.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created aggregation, RIDGID filtering, and ordering tests.</CLOG>
from ridgid_battery.dto_bridge import Advertisement
from ridgid_battery.fnc_summarize_scan import RIDGID_SERVICE_UUID, summarize_scan


def _adv(
    address: str, rssi: int, ts: str, name: str = "", uuids: tuple[str, ...] = ()
) -> Advertisement:
    return Advertisement(
        ts=ts,
        address=address,
        rssi=rssi,
        name=name,
        adv_type="ConnectableUndirected",
        service_uuids=uuids,
        manufacturer=(),
    )


def test_merges_per_address_and_keeps_name_from_scan_response() -> None:
    advs = [
        _adv("AAAAAAAAAAAA", -70, "t1"),
        _adv("AAAAAAAAAAAA", -60, "t2", name="RIDGID Battery"),
        _adv("AAAAAAAAAAAA", -65, "t3"),
    ]
    [dev] = summarize_scan(advs, ridgid_only=False)
    assert dev.address == "AAAAAAAAAAAA"
    assert dev.name == "RIDGID Battery"
    assert dev.best_rssi == -60
    assert dev.last_rssi == -65
    assert dev.count == 3
    assert (dev.first_seen, dev.last_seen) == ("t1", "t3")
    assert dev.is_ridgid


def test_ridgid_detected_by_service_uuid_without_name() -> None:
    [dev] = summarize_scan(
        [_adv("BBBBBBBBBBBB", -50, "t", uuids=(RIDGID_SERVICE_UUID,))], ridgid_only=True
    )
    assert dev.is_ridgid


def test_ridgid_only_filters_and_sorts_by_signal() -> None:
    advs = [
        _adv("111111111111", -80, "t", name="RIDGID Battery"),
        _adv("222222222222", -40, "t", name="Galaxy Watch"),
        _adv("333333333333", -55, "t", name="RIDGID Battery"),
    ]
    result = summarize_scan(advs, ridgid_only=True)
    assert [d.address for d in result] == ["333333333333", "111111111111"]
    everything = summarize_scan(advs, ridgid_only=False)
    assert [d.address for d in everything] == ["222222222222", "333333333333", "111111111111"]


# <FILE>tests/test_fnc_summarize_scan.py</FILE> - <DESC>Tests for aggregating advertisements into per-device scan results.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
