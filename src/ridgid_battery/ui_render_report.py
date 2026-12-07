# <FILE>src/ridgid_battery/ui_render_report.py</FILE> - <DESC>Render a decoded snapshot as a grouped plain-text report with confidence tags.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 2 (read).</WCTX>
# <CLOG>Created grouped report renderer.</CLOG>
from datetime import datetime

from ridgid_battery.col_address import format_address
from ridgid_battery.col_snapshot_json import iso_utc
from ridgid_battery.dto_bridge import Snapshot
from ridgid_battery.dto_decoded import DecodedField, JsonValue

GROUPS = (
    ("identity", "Identity"),
    ("cells", "Cells"),
    ("pack", "Pack"),
    ("status", "Status"),
    ("clock", "Clock"),
    ("history", "History"),
    ("control", "Control"),
    ("unknown", "Undecoded"),
)
_CONF = {"high": "high", "medium": "med", "low": "low", "unknown": "?"}
_MAX_VALUE = 44


def _fmt(value: JsonValue) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.3f}"
    if isinstance(value, list):
        return "[" + ", ".join(_fmt(v) for v in value) + "]"
    return str(value)


def _line(f: DecodedField) -> str:
    text = _fmt(f.value) + (f" {f.unit}" if f.unit and f.value is not None else "")
    if len(text) > _MAX_VALUE:
        text = text[: _MAX_VALUE - 1] + "…"
    label = f"{f.label} ({f.uuid[:8]})" if f.group == "unknown" else f.label
    note = f"  {f.note}" if f.note else ""
    return f"  {label:<40} {text:<{_MAX_VALUE}} [{_CONF[f.confidence]}]{note}"


def render_report(snapshot: Snapshot, fields: list[DecodedField], captured: datetime) -> str:
    dev = snapshot.device
    lines = [
        f"{dev.name}  {format_address(dev.address)}  ({dev.connection}, read {iso_utc(captured)})",
        "confidence: high = certain, med = strong evidence, low = hypothesis, ? = unknown",
    ]
    for group, heading in GROUPS:
        members = [f for f in fields if f.group == group]
        if members:
            lines.append(f"\n── {heading}")
            lines.extend(_line(f) for f in members)
    return "\n".join(lines)


# <FILE>src/ridgid_battery/ui_render_report.py</FILE> - <DESC>Render a decoded snapshot as a grouped plain-text report with confidence tags.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
