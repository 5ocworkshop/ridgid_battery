# <FILE>src/ridgid_battery/col_address.py</FILE> - <DESC>Bluetooth address normalization and display formatting.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created normalize_address and format_address.</CLOG>
import re

_HEX12 = re.compile(r"[0-9A-F]{12}")


def normalize_address(raw: str) -> str:
    """Return the 12-hex-digit upper-case form of a Bluetooth address (separators removed)."""
    cleaned = raw.strip().replace(":", "").replace("-", "").upper()
    if not _HEX12.fullmatch(cleaned):
        raise ValueError(f"not a Bluetooth address: {raw!r} (expected e.g. F8:F0:05:00:00:01)")
    return cleaned


def format_address(address: str) -> str:
    """Format a normalized address as colon-separated pairs."""
    return ":".join(address[i : i + 2] for i in range(0, 12, 2))


# <FILE>src/ridgid_battery/col_address.py</FILE> - <DESC>Bluetooth address normalization and display formatting.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
