# <FILE>src/rigid_battery/errors.py</FILE> - <DESC>Typed error hierarchy with CLI exit codes.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created error categories mapped to the exit codes in docs/ARCHITECTURE.md.</CLOG>


class RigidBatteryError(Exception):
    """Base error; `exit_code` is the CLI exit status for this category."""

    exit_code = 1


class HelperBuildError(RigidBatteryError):
    """The Windows helper is missing, cannot be built, or its toolchain is unavailable."""

    exit_code = 3


class DeviceNotFoundError(RigidBatteryError):
    """The requested battery is not reachable over Bluetooth."""

    exit_code = 4


class RadioUnavailableError(RigidBatteryError):
    """The Windows Bluetooth radio is off or unavailable."""

    exit_code = 4


class BridgeProtocolError(RigidBatteryError):
    """The helper violated the JSON-lines contract or failed internally."""

    exit_code = 5


class GattError(RigidBatteryError):
    """GATT discovery or reads failed on a reachable device."""

    exit_code = 5


class HelperTimeoutError(RigidBatteryError):
    """The helper did not finish within its deadline."""

    exit_code = 5


# <FILE>src/rigid_battery/errors.py</FILE> - <DESC>Typed error hierarchy with CLI exit codes.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
