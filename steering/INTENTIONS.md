<!-- <FILE>steering/INTENTIONS.md</FILE> - <DESC>Concise project purpose and durable steering decisions for ridgid_battery.</DESC> -->
<!-- <VERS>VERSION: 0.3.0</VERS> -->
<!-- <WCTX>Owner request 2026-12-07: approve GATT write/control features with strict safety guards around lock and passkey commands.</WCTX> -->
<!-- <CLOG>Recorded owner approval for GATT write commands in helper contract v2 with mandatory confirmation guards around lock/passkey operations.</CLOG> -->

# ridgid_battery intentions

This required reading captures why the project exists and the durable decisions that steer it. Update it whenever project direction changes.

## 1. Serve a clear purpose

Read every available stat and telemetry value from the owner's RIDGID 18V OCTANE Bluetooth batteries (first unit: R8400806 6Ah, FW 02.00.07) over Bluetooth LE, decode it, and keep a history. RIDGID's current app no longer supports these packs, so this tool restores visibility into pack health (cell balance, voltages, history, lock state).

## 2. Define success and scope

Goals: discover nearby RIDGID batteries; dump and decode a full snapshot; log snapshots over time; present battery telemetry and safe control actions in a self-contained local web dashboard (static HTML export and local stdlib HTTP server); support battery control commands (rename, locate LED/audio, RTC clock sync, audio alerts, passkey status check, EDR/amp-trace pull, and strictly guarded lock/passkey commands); document the BLE GATT protocol in `docs/PROTOCOL.md` with explicit confidence levels. Non-goals: mobile/native GUI apps; cloud accounts or credential cracking.

## 3. Favor quality, determinism, and trust

Build maintainable behavior whose inputs, outputs, and dependencies are explicit. Prefer reproducible evidence and honest failure reporting over guesses, hidden state, or fragile shortcuts. Every decoded field carries a confidence label (high/medium/low/unknown) and the raw bytes alongside it.

## 4. Keep architecture simple and cohesive

Choose the smallest design that satisfies a proven requirement. Give each decision one clear owner, keep interfaces narrow, and add abstraction only when current repetition or behavior earns it.

## 5. Work from evidence, top down

Read this file first, then run `ofpf-orientation --root <absolute-repo-path>` before other investigation. Verify source, callers, boundaries, tests, and impact with the OFPF semantic suite rather than inferring repository behavior.

## 6. Deliver tested, complete increments

For behavior changes, observe a focused test fail before implementing the minimum passing change. Finish each increment through its real interface, diagnostics, documentation, and relevant validation gates.

## 7. Run heavy work in Rust

When tooling is written in a language other than Rust and a task is long-running, large-data, high-frequency or highly repetitive, its hot-path kernels are written in Rust, chosen by profile, not by guess. Current workload (a few BLE reads per second, small JSONL logs) does not warrant it.

## 8. Preserve project boundaries and decisions

- **Self-contained, nothing installed on Windows (owner, 2026-12-07).** WSL2 has no Bluetooth passthrough; the Windows radio is reached by `build/ridgid-ble-bridge.exe`, compiled from `helper/*.cs` with the in-box .NET Framework `csc.exe` (C# 5) against `C:\Windows\System32\WinMetadata`, and run from the Linux filesystem via WSL interop. Building needs `C:` mounted (the owner keeps automount off; `sudo mount -t drvfs C: /mnt/c -o ro,metadata`); running does not.
- **Boundary:** the helper is a thin Windows I/O adapter that emits versioned JSON lines (contract in `docs/ARCHITECTURE.md`). All decoding, logging, and presentation live in the Python package `src/ridgid_battery/` (uv, stdlib-only runtime). Keep protocol knowledge out of the helper.
- **Safety & write guards (owner, 2026-12-07):** GATT write support in `helper/` is explicitly owner-approved as a dumb transport (`write` subcommand in contract v2). All protocol framing and safety checks stay in Python. Because RIDGID OCTANE packs have **no physical factory-reset button** for clearing a lost passkey or locked battery, high-risk commands (`lock` enable and `passkey` set/clear) MUST require explicit confirmation flags in CLI (`--confirm-lock`, `--confirm-passkey`) and remain disabled (`403`) on the local web server unless started explicitly with `--allow-dangerous-writes` plus per-request confirmation.

## 9. Keep guidance current and concise

Record durable direction here, detailed designs in `docs/ARCHITECTURE.md`, protocol knowledge in `docs/PROTOCOL.md`. Remove stale intentions so agents do not implement yesterday's assumptions.

<!-- <FILE>steering/INTENTIONS.md</FILE> - <DESC>Concise project purpose and durable steering decisions for ridgid_battery.</DESC> -->
<!-- <VERS>END OF VERSION: 0.3.0</VERS> -->
