# <FILE>src/ridgid_battery/fnc_build_helper.py</FILE> - <DESC>Compile the Windows BLE helper with the in-box csc.exe; skip when sources are unchanged.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan): self-contained build, nothing installed on Windows.</WCTX>
# <CLOG>Created hash-stamped, atomic helper build with stale-exe fallback when C: is unmounted.</CLOG>
import hashlib
import logging
import os
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from ridgid_battery.errors import HelperBuildError

log = logging.getLogger(__name__)

_FRAMEWORK = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319"
_WINMD = r"C:\Windows\System32\WinMetadata"
DEFAULT_REFERENCES: tuple[str, ...] = (
    rf"{_FRAMEWORK}\System.Runtime.dll",
    rf"{_FRAMEWORK}\System.Runtime.InteropServices.WindowsRuntime.dll",
    rf"{_WINMD}\Windows.Foundation.winmd",
    rf"{_WINMD}\Windows.Devices.winmd",
    rf"{_WINMD}\Windows.Storage.winmd",
)
DEFAULT_CSC = Path("/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe")
MOUNT_HINT = "sudo mkdir -p /mnt/c && sudo mount -t drvfs C: /mnt/c -o ro,metadata"
COMPILE_TIMEOUT_S = 180


@dataclass(frozen=True, slots=True)
class BuildConfig:
    sources: Path
    out_exe: Path
    csc: Path
    references: tuple[str, ...]
    to_windows: Callable[[Path], str]


@dataclass(frozen=True, slots=True)
class BuildResult:
    exe: Path
    action: Literal["built", "up_to_date", "stale_kept"]


def wsl_to_windows(path: Path) -> str:
    """Convert a Linux path to the Windows form csc.exe understands (via `wslpath -w`)."""
    try:
        proc = subprocess.run(
            ["wslpath", "-w", str(path)], capture_output=True, text=True, check=True, timeout=10
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise HelperBuildError(f"wslpath failed for {path}: {exc}") from exc
    return proc.stdout.strip()


def default_build_config(repo_root: Path) -> BuildConfig:
    return BuildConfig(
        sources=repo_root / "helper",
        out_exe=repo_root / "build" / "ridgid-ble-bridge.exe",
        csc=Path(os.environ.get("RIDGID_CSC", str(DEFAULT_CSC))),
        references=DEFAULT_REFERENCES,
        to_windows=wsl_to_windows,
    )


def build_helper(config: BuildConfig, *, force: bool = False) -> BuildResult:
    """Ensure `config.out_exe` matches the current sources; compile only when needed."""
    sources = sorted(config.sources.glob("*.cs"))
    if not sources:
        raise HelperBuildError(f"no .cs sources in {config.sources}")
    digest = _digest(sources, config.references)
    stamp = config.out_exe.with_name(config.out_exe.name + ".sha256")
    current = config.out_exe.exists() and stamp.exists() and stamp.read_text().strip() == digest
    if current and not force:
        log.debug("helper up to date: %s", config.out_exe)
        return BuildResult(config.out_exe, "up_to_date")
    if not config.csc.exists():
        if config.out_exe.exists() and not force:
            log.warning(
                "helper sources changed but compiler %s is not reachable (C: not "
                "mounted?); using existing %s",
                config.csc,
                config.out_exe,
            )
            return BuildResult(config.out_exe, "stale_kept")
        raise HelperBuildError(
            f"C# compiler not found at {config.csc}. Mount the Windows C: drive first:\n"
            f"  {MOUNT_HINT}\n(or set RIDGID_CSC to csc.exe's Linux path)"
        )
    _compile(config, sources)
    _atomic_write(stamp, digest + "\n")
    log.info("built helper %s", config.out_exe)
    return BuildResult(config.out_exe, "built")


def _compile(config: BuildConfig, sources: list[Path]) -> None:
    config.out_exe.parent.mkdir(parents=True, exist_ok=True)
    tmp = config.out_exe.with_name(config.out_exe.stem + ".tmp.exe")
    cmd = [
        str(config.csc),
        "-nologo",
        "-optimize+",
        "-target:exe",
        f"-out:{config.to_windows(tmp)}",
        *(f"-r:{ref}" for ref in config.references),
        *(config.to_windows(src) for src in sources),
    ]
    log.debug("compile: %s", cmd)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=COMPILE_TIMEOUT_S,
            check=False,
        )
        if proc.returncode != 0 or not tmp.exists():
            output = (proc.stdout + proc.stderr).strip()[-2000:]
            raise HelperBuildError(f"helper compile failed (rc={proc.returncode}):\n{output}")
        tmp.chmod(0o755)
        os.replace(tmp, config.out_exe)
    except subprocess.TimeoutExpired as exc:
        raise HelperBuildError(f"compiler timed out after {COMPILE_TIMEOUT_S}s") from exc
    except OSError as exc:
        raise HelperBuildError(f"could not run compiler {config.csc}: {exc}") from exc
    finally:
        tmp.unlink(missing_ok=True)


def _digest(sources: list[Path], references: tuple[str, ...]) -> str:
    h = hashlib.sha256()
    for ref in references:
        h.update(ref.encode() + b"\0")
    for src in sources:
        h.update(src.name.encode() + b"\0" + src.read_bytes() + b"\0")
    return h.hexdigest()


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


# <FILE>src/ridgid_battery/fnc_build_helper.py</FILE> - <DESC>Compile the Windows BLE helper with the in-box csc.exe; skip when sources are unchanged.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
