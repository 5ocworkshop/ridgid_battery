# <FILE>tests/test_col_address.py</FILE> - <DESC>Tests for Bluetooth address normalization and formatting.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created normalization and formatting tests.</CLOG>
import pytest

from ridgid_battery.col_address import format_address, normalize_address


@pytest.mark.parametrize(
    "raw", ["F8:F0:05:00:00:01", "f8f005000001", "f8-f0-05-00-00-01", " F8F005000001 "]
)
def test_normalize_accepts_common_forms(raw: str) -> None:
    assert normalize_address(raw) == "F8F005000001"


@pytest.mark.parametrize("raw", ["", "F8F0050000", "F8F005000001AA", "G8F005000001"])
def test_normalize_rejects_invalid(raw: str) -> None:
    with pytest.raises(ValueError, match="Bluetooth address"):
        normalize_address(raw)


def test_format() -> None:
    assert format_address("F8F005000001") == "F8:F0:05:00:00:01"


# <FILE>tests/test_col_address.py</FILE> - <DESC>Tests for Bluetooth address normalization and formatting.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
