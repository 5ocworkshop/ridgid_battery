<!-- <FILE>README.md</FILE> - <DESC>Project overview, Bluetooth discovery instructions, CLI commands, and dashboard usage for RIDGID 18V OCTANE batteries.</DESC> -->
<!-- <VERS>VERSION: 0.2.0</VERS> -->
<!-- <WCTX>Public repository cleanup: remove legacy app references and real device addresses.</WCTX> -->
<!-- <CLOG>Cleaned documentation links, placeholder example MAC, and telemetry field descriptions.</CLOG> -->

# RIDGID 18V OCTANE Battery Reader & Dashboard

A **strictly read-only** BLE diagnostic reader and local web dashboard for **RIDGID 18V OCTANE Bluetooth** battery packs (`R8400803`, `R8400806`, `R8400809`, `R840088`). Built for WSL2 + Windows BLE using a tiny C# WinRT bridge (`build/rigid-ble-bridge.exe`) and zero-dependency Python 3.12+.

> **Safety boundary:** The BLE bridge contains **no GATT write code**. It cannot lock, brick, clear passkeys, or alter firmware state on a battery pack.

---

## Putting a Battery into Bluetooth Discovery Mode

RIDGID 18V OCTANE batteries sleep their BLE radio when idle (and may stay silent even when powering a light or tool). To wake a pack so it advertises over Bluetooth:

1. **Confirm the pack has Bluetooth:** look for the **Bluetooth logo** printed on the side of the battery casing (OCTANE Bluetooth models only; standard / MAX Output 18V packs have no BLE radio).
2. **Press and hold the fuel-gauge button for 3–5 seconds** until the **blue Bluetooth LED** lights up or begins flashing.
   - A quick tap only checks the 4 green charge-level LEDs and may not start BLE advertising.
   - Holding the button asserts the pack's BLE pairing-mode advertisement flag (`scanRecord[24] == 0x01`) and wakes the radio for discovery.
3. **Run a scan immediately** (within ~15–20 seconds while the pack is awake):
   ```bash
   just scan
   # or longer window / show all nearby BLE devices:
   uv run rigid-battery scan --seconds 20
   uv run rigid-battery scan --seconds 20 --all
   ```

### Troubleshooting Discovery
- **No blue LED when holding the button:** Seat the battery briefly on a RIDGID 18V charger to wake the BMS / Bluetooth MCU from deep sleep or low-voltage cutoff, then try the 3–5 second hold again.
- **Previously paired to an old phone:** You do **not** need to reset or unpair the battery to read it here. Passkey locking on these packs only guards write commands (`USER_LOCKOUT`, `SET_NEW_PASSKEY`, etc.) — all telemetry and diagnostic GATT characteristics are open for read-only inspection as soon as the radio advertises. *(Note: RIDGID OCTANE packs have no physical factory-reset button combo for clearing an old passkey.)*
- **Already connected elsewhere:** Close any active Bluetooth connection from a nearby phone; BLE peripherals stop advertising while connected to another central device.

---

## Quick Start

### 1. Build the Windows BLE Bridge (one-time)
```bash
just build-helper
```
Compiles `helper/` into `build/rigid-ble-bridge.exe` via Windows `dotnet.exe` (works from WSL2 without mounting `C:`).

### 2. Scan & Read a Battery
```bash
# Discover awake RIDGID OCTANE packs
just scan

# Read all 24 GATT characteristics and save a JSON snapshot under data/<ADDRESS>/
just read F8:F0:05:00:00:01
```

### 3. View the Web Dashboard
- **Static self-contained HTML export** (opens directly in any browser, no server or CDN required):
  ```bash
  just dashboard
  # writes data/dashboard.html
  ```
- **Local live dashboard server** (read-only HTTP server with **Scan BLE** and **Read Now** buttons and multi-battery tabs):
  ```bash
  just dashboard-serve
  # serves http://127.0.0.1:8765
  ```

### 4. Run Checks
```bash
just check   # ruff format --check, ruff check, mypy --strict, pytest
```

---

## What Gets Decoded

All 24 GATT characteristics exposed by `R8400806` (FW `02.00.07`, SW `00.03.94`) are decoded with explicit confidence markers (`high`, `med`, `low`):

- **Identity:** model, rated capacity (`3`/`6`/`9 Ah`), board & pack serial numbers, derived manufacture date, HW/FW/SW revisions, custom device name, GAP appearance.
- **Live Pack Telemetry:** pack voltage, voltage-based SoC estimate, fuel-gauge LEDs (`0–4`), pack temperature (°C/°F + Cold/Normal/Hot thresholds), live measured current (`mA`), CC/CV charge taper current, pack mode (`idle`/`charging`/`discharging`/`protection_lockout`/`defective`).
- **Health & Extremes:** recorded per-cell max charge voltages and min discharge voltages (with spread and independent per-cell timestamps), 5 recorded pack voltage samples, min/max lifetime pack temperatures, shutdown counters, 21-bit `PackStatus` fault/status bitfield, 7-bit audio alerts, user lock type (`NONE`/`MANUAL`/`PROXIMITY`/`DELAYED`/`SCHEDULED`).
- **Lifetime History & Diagnostics:** first-charged and last-charged timestamps, charge & discharge cycles, cumulative Ah and runtime hours, time-between-charges stats, battery RTC & host clock drift, EDR record header (or `idle`), amp-trace stream status, last OCTANE tool ID (`5a11c2c8`), and last command response.

---

## Documentation

- [docs/PROTOCOL.md](docs/PROTOCOL.md) — BLE GATT protocol specification, byte layouts, bitfields, SoC curve, and confidence levels.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Module layout and read-only bridge architecture.
- [steering/INTENTIONS.md](steering/INTENTIONS.md) — Project goals, constraints, and durable decisions.

<!-- <FILE>README.md</FILE> - <DESC>Project overview, Bluetooth discovery instructions, CLI commands, and dashboard usage for RIDGID 18V OCTANE batteries.</DESC> -->
<!-- <VERS>END OF VERSION: 0.2.0</VERS> -->
