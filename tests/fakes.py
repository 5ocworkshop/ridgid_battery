# <FILE>tests/fakes.py</FILE> - <DESC>Builds fake helper executables that replay scripted contract output.</DESC>
# <VERS>VERSION: 0.2.0</VERS>
# <WCTX>Slice 1 (scan): exercise the real subprocess path without Windows.</WCTX>
# <CLOG>Added real-capture fixture loaders.</CLOG>
import json
import sys
from pathlib import Path
from typing import Any

from ridgid_battery.dto_bridge import Characteristic, DeviceInfo, Snapshot
from ridgid_battery.fnc_parse_bridge_line import parse_bridge_line

FIXTURES = Path(__file__).parent / "fixtures"


def make_fake_helper(
    directory: Path,
    lines: list[dict[str, Any] | str],
    exit_code: int = 0,
    sleep_s: float = 0.0,
    stderr: str = "",
) -> Path:
    """Write an executable script that prints `lines` (dicts become JSON) and records argv."""
    rendered = [ln if isinstance(ln, str) else json.dumps(ln) for ln in lines]
    argv_file = directory / "argv.json"
    script = directory / "fake_helper.py"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys, time\n"
        f"open({str(argv_file)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        f"time.sleep({sleep_s!r})\n"
        f"sys.stderr.write({stderr!r})\n"
        f"for line in {rendered!r}:\n"
        "    print(line, flush=True)\n"
        f"sys.exit({exit_code})\n"
    )
    script.chmod(0o755)
    return script


def recorded_argv(directory: Path) -> list[str]:
    result: list[str] = json.loads((directory / "argv.json").read_text())
    return result


def fixture_lines(name: str = "read_r8400806.jsonl") -> list[str]:
    """Real helper output captured from the owner's R8400806 (serials anonymized)."""
    return (FIXTURES / name).read_text().splitlines()


def fixture_snapshot(name: str = "read_r8400806.jsonl") -> Snapshot:
    msgs = [parse_bridge_line(line) for line in fixture_lines(name)]
    [device] = [m for m in msgs if isinstance(m, DeviceInfo)]
    return Snapshot(
        device=device, characteristics=tuple(m for m in msgs if isinstance(m, Characteristic))
    )


HELLO: dict[str, Any] = {
    "type": "hello",
    "schema": 1,
    "helper": "ridgid-ble-bridge",
    "version": "0.1.0",
}
END: dict[str, Any] = {"type": "end", "ok": True}

# <FILE>tests/fakes.py</FILE> - <DESC>Builds fake helper executables that replay scripted contract output.</DESC>
# <VERS>END OF VERSION: 0.2.0</VERS>
