# <FILE>src/ridgid_battery/ui_render_scan.py</FILE> - <DESC>Render scan results as a plain-text table.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created scan table with summary line and wake-up hint when nothing is found.</CLOG>
from ridgid_battery.col_address import format_address
from ridgid_battery.fnc_summarize_scan import ScannedDevice

WAKE_HINT = (
    "No RIDGID battery heard. Packs appear to broadcast only while awake: try putting it on a "
    "tool or charger, or pressing the charge-gauge button, then scan again.\n"
    "Note: a battery that Windows is currently connected to may not broadcast; "
    "`ridgid-battery read <address>` can still reach it."
)


def render_scan(
    devices: list[ScannedDevice], *, total_devices: int, seconds: int, ridgid_only: bool
) -> str:
    ridgid_count = sum(1 for d in devices if d.is_ridgid)
    noun = "battery" if ridgid_count == 1 else "batteries"
    lines = [
        f"{ridgid_count} RIDGID {noun} found ({total_devices} BLE devices heard in {seconds} s)"
    ]
    if devices:
        lines.append("")
        lines.append(
            f"  {'address':<17}  {'name':<24} {'best':>5} {'last':>5} {'advs':>5}  last seen"
        )
        for d in devices:
            mark = "*" if d.is_ridgid and not ridgid_only else " "
            name = d.name or "(no name)"
            lines.append(
                f"{mark} {format_address(d.address):<17}  {name[:24]:<24} {d.best_rssi:>5} "
                f"{d.last_rssi:>5} {d.count:>5}  {d.last_seen}"
            )
        if not ridgid_only:
            lines.append("\n* = RIDGID battery")
    if ridgid_count == 0:
        lines.append("")
        lines.append(WAKE_HINT)
    return "\n".join(lines)


# <FILE>src/ridgid_battery/ui_render_scan.py</FILE> - <DESC>Render scan results as a plain-text table.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
