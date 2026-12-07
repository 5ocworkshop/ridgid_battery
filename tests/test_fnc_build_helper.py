# <FILE>tests/test_fnc_build_helper.py</FILE> - <DESC>Tests for compiling the Windows helper with skip-if-unchanged and atomic output.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created build tests driven by a fake csc that writes its -out: target.</CLOG>
import json
import sys
from pathlib import Path

import pytest

from ridgid_battery.errors import HelperBuildError
from ridgid_battery.fnc_build_helper import BuildConfig, build_helper


def _fake_csc(directory: Path, *, fail: bool = False) -> Path:
    script = directory / "csc.py"
    log = directory / "csc_calls.jsonl"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"open({str(log)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        f"if {fail!r}:\n"
        "    print('Program.cs(3,1): error CS1002: ; expected'); sys.exit(1)\n"
        "out = next(a[5:] for a in sys.argv if a.startswith('-out:'))\n"
        "open(out, 'w').write('MZ fake exe')\n"
    )
    script.chmod(0o755)
    return script


def _calls(directory: Path) -> list[list[str]]:
    path = directory / "csc_calls.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


@pytest.fixture
def layout(tmp_path: Path) -> tuple[Path, Path, Path]:
    src = tmp_path / "helper"
    src.mkdir()
    (src / "Program.cs").write_text("class P {}")
    (src / "Other.cs").write_text("class O {}")
    out = tmp_path / "build" / "bridge.exe"
    return tmp_path, src, out


def _config(tmp: Path, src: Path, out: Path, csc: Path) -> BuildConfig:
    return BuildConfig(
        sources=src, out_exe=out, csc=csc, references=("R1.dll", "W.winmd"), to_windows=str
    )


def test_builds_then_skips_when_unchanged(layout: tuple[Path, Path, Path]) -> None:
    tmp, src, out = layout
    cfg = _config(tmp, src, out, _fake_csc(tmp))
    first = build_helper(cfg)
    assert first.action == "built"
    assert out.read_text() == "MZ fake exe"
    assert out.stat().st_mode & 0o111
    [args] = _calls(tmp)
    assert "-r:R1.dll" in args
    assert "-r:W.winmd" in args
    assert [a for a in args if a.endswith(".cs")] == [
        str(src / "Other.cs"),
        str(src / "Program.cs"),
    ]
    assert not any(p.name.endswith(".tmp.exe") for p in out.parent.iterdir())

    assert build_helper(cfg).action == "up_to_date"
    assert len(_calls(tmp)) == 1


def test_rebuilds_when_source_changes_or_forced(layout: tuple[Path, Path, Path]) -> None:
    tmp, src, out = layout
    cfg = _config(tmp, src, out, _fake_csc(tmp))
    build_helper(cfg)
    (src / "Program.cs").write_text("class P { int x; }")
    assert build_helper(cfg).action == "built"
    assert build_helper(cfg, force=True).action == "built"
    assert len(_calls(tmp)) == 3


def test_compile_error_reports_output_and_keeps_old_exe(layout: tuple[Path, Path, Path]) -> None:
    tmp, src, out = layout
    build_helper(_config(tmp, src, out, _fake_csc(tmp)))
    (src / "Program.cs").write_text("broken")
    bad = _config(tmp, src, out, _fake_csc(tmp / "build", fail=True))
    with pytest.raises(HelperBuildError, match="CS1002"):
        build_helper(bad)
    assert out.read_text() == "MZ fake exe"


def test_missing_compiler_without_exe_explains_mount(layout: tuple[Path, Path, Path]) -> None:
    tmp, src, out = layout
    with pytest.raises(HelperBuildError, match="mount -t drvfs"):
        build_helper(_config(tmp, src, out, tmp / "missing_csc.exe"))


def test_missing_compiler_with_existing_exe_keeps_stale(layout: tuple[Path, Path, Path]) -> None:
    tmp, src, out = layout
    build_helper(_config(tmp, src, out, _fake_csc(tmp)))
    (src / "Program.cs").write_text("changed")
    result = build_helper(_config(tmp, src, out, tmp / "missing_csc.exe"))
    assert result.action == "stale_kept"
    assert result.exe == out


def test_no_sources(tmp_path: Path) -> None:
    (tmp_path / "helper").mkdir()
    cfg = _config(tmp_path, tmp_path / "helper", tmp_path / "b.exe", _fake_csc(tmp_path))
    with pytest.raises(HelperBuildError, match=r"no \.cs sources"):
        build_helper(cfg)


# <FILE>tests/test_fnc_build_helper.py</FILE> - <DESC>Tests for compiling the Windows helper with skip-if-unchanged and atomic output.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
