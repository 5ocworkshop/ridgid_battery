# <FILE>src/ridgid_battery/dto_decoded.py</FILE> - <DESC>Decoded telemetry field DTO with confidence labelling.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 2 (read).</WCTX>
# <CLOG>Created DecodedField and Confidence.</CLOG>
from dataclasses import dataclass
from typing import Literal

type Confidence = Literal["high", "medium", "low", "unknown"]
type JsonScalar = str | int | float | bool | None
type JsonValue = JsonScalar | list[JsonScalar]


@dataclass(frozen=True, slots=True)
class DecodedField:
    """One interpreted value. `uuid`/`raw_hex` are filled in by fnc_decode_snapshot."""

    group: str
    key: str
    label: str
    value: JsonValue
    unit: str = ""
    confidence: Confidence = "unknown"
    note: str = ""
    uuid: str = ""
    raw_hex: str | None = None


# <FILE>src/ridgid_battery/dto_decoded.py</FILE> - <DESC>Decoded telemetry field DTO with confidence labelling.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
