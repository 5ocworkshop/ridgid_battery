<!-- <FILE>docs/PROTOCOL.md</FILE> - <DESC>BLE GATT protocol specification for RIDGID 18V OCTANE Bluetooth batteries with explicit confidence levels.</DESC> -->
<!-- <VERS>VERSION: 0.4.0</VERS> -->
<!-- <WCTX>GATT write/control command specification (section 6 expanded with full wire layouts and safety notes).</WCTX> -->
<!-- <CLOG>Documented full byte-level command framing for all 9 opcodes, 20-byte weekly schedule bit-packing, MTU/notification requirements, and lock/passkey safety warnings.</CLOG> -->

# RIDGID 18V OCTANE Bluetooth Battery Protocol

Wire-level BLE GATT specification verified against live captures from RIDGID 18V OCTANE R8400806 6 Ah packs (HW `Q`, FW `02.00.07`, SW `00.03.94`).

Confidence levels used throughout:
- **High:** confirmed wire layout and units.
- **Medium / Low (inferred):** field layout or unit inferred from multi-pack live captures.

> **Safety warning:** Passkey and lock commands (`0x01`, `0x03`) modify persistent pack state. RIDGID 18V OCTANE packs have **no physical factory-reset button** to clear a forgotten passkey or locked pack. Always keep a backup of any passkey before writing `SET_NEW_PASSKEY` or enabling a lock.

---

## 1. Discovery & Standard Services

### BLE Advertising
- Device name starts with `"RIDGID Battery"`.
- Holding the fuel-gauge button for 3–5 seconds activates pairing/discovery mode (blue LED lights/flashes) and sets raw `scanRecord[24] == 0x01`.

### Generic Access (`00001800-0000-1000-8000-00805f9b34fb`) & Device Information (`0000180a-0000-1000-8000-00805f9b34fb`)

| UUID | Name | Format | Notes |
|---|---|---|---|
| `2a00` | `DEVICE_NAME` (GAP) | ASCII | `"RIDGID Battery"` |
| `2a01` | `APPEARANCE` (GAP) | `u16 LE` | Standard Bluetooth SIG Appearance (`0x0000` = Unknown). |
| `2a24` | `MODEL_NUMBER` | ASCII | Known rated capacities: `R8400806` (6 Ah), `R8400809` (9 Ah), `R8400803` (3 Ah), `R840088` (3 Ah). |
| `2a25` | `SERIAL_NUMBER` | ASCII | `<board_serial>|<pack_serial>`. Manufacture date is encoded in `pack_serial`: `20` + `chars[2:4]` (year), `chars[4:6]` (week of year), `chars[6]` (day of week, 1=Sun). Example: `CS18321N000001` → 2018 W32 Sun (`2018-08-05`). |
| `2a26` | `FIRMWARE_VERSION` | ASCII | e.g. `02.00.07` |
| `2a27` | `HARDWARE_REVISION` | ASCII | e.g. `Q` |
| `2a28` | `SOFTWARE_REVISION` | ASCII | e.g. `00.03.94` |
| `2a29` | `MANUFACTURER_NAME` | ASCII | `"RIDGID"` |

---

## 2. Custom RIDGID Battery Service (`445f2252-f66d-4e4d-9ec6-8cf4ce917611`)

All 2-byte and 4-byte integer fields are **big-endian**, with two exceptions:
1. `pack_status_flags` (`997b6eca-…` bytes `[1:4]`) is **24-bit little-endian**: `b0 | (b1 << 8) | (b2 << 16)`.
2. `EDR_DATA` / `AMP_TRACE_DATA` 4-byte record header packs a 22-bit `record_number` and 10-bit `message_type` little-endian across bytes `0..3`.

| Handle (R8400806) | UUID | Characteristic | Len | Confidence | Summary |
|---:|---|---|---:|---|---|
| 21 | `b075b9bb-096b-467d-bf81-406f62e24a5e` | `DATE_CHARGE` | 4 | High | First-charged timestamp (`u32 BE` Unix s) |
| 24 | `66b6ec62-eede-447c-8442-75ae2e98b8a9` | `BATTERY_PACK_CURRENT_STATE` | 17 | High | Temp, pack V, cumulative A·s, fuel-gauge LEDs, runtime s, live current mA, charge taper current |
| 27 | `e4f26ee3-3d05-4777-af27-5d05ca93d204` | `TOTAL_DISCHARGE_CYCLES_ON_PACK` | 14 | Med | `u32 BE` discharge cycles + 5 × `u16 BE` pack mV samples |
| 30 | `f9d8f84e-97fd-4783-bdc9-2dd15d63a3cd` | `VOLTAGE_CURRENT_TEMPERATURE_SHUT_DOWN` | 16 | High / Low | `[14:16]` `i16 BE` total charge cycles (High); `[0:14]` 7 × `u16 BE` event/shutdown counters (Low) |
| 33 | `087c88a6-5b4e-4593-ae51-ec317a0f8aa7` | `MAXIMUM_CELL_VOLTAGE_CHARGE` | 30 | Med | 5 × (`u16 BE` peak charge cell mV, `u32 BE` Unix s) — **recorded peaks, not live cells** |
| 36 | `cd0447e8-370a-4aa8-aa3a-94358df891c3` | `MINIMUM_CELL_VOLTAGE_DISCHARGE` | 30 | Med | 5 × (`u16 BE` min discharge cell mV, `u32 BE` Unix s) |
| 39 | `bb22501e-18e6-4f9d-bcb4-24c327cf5a78` | `MINIMUM_PACK_TEMPERATURE` | 14 | High / Med | `[10:14]` `u32 BE` last-charged Unix s (High); `[0:10]` `(i8 min °C, u32 ts, i8 max °C, u32 ts)` (Med) |
| 42 | `5a11c2c8-06df-4054-8912-9120d527c5e5` | `OCTANE_TOOL_INFO` | 40 | Med | Null-padded ASCII last OCTANE tool record (e.g. `0\|0\|R860443`; all zero when unset) |
| 45 | `d3bbe6b2-92e0-4554-8fc8-e62ff62d5616` | `EDR_DATA` | 1 / 22 | High | Event Data Recorder record (`record_number`, `message_type`, + 18B payload; `0x00` when idle) |
| 48 | `283a0cc8-fbaf-4e31-8ddc-3a7e5ebae10e` | `AMP_TRACE_DATA` | 1 / var | High | Amp-trace stream (same 4B header as `EDR_DATA`; `0x00` when idle) |
| 51 | `48aef074-4f9a-49c4-991a-298f489eeea1` | `TIME_BETWEEN_CHARGES` | 12 | Med / Low | `u32 BE` max gap s, `u32 BE` last charge-start timestamp, `u32 BE` cumulative time between charges s |
| 54 | `e50a1b8a-dddd-4b88-a75d-54d24d69efa4` | `COMMAND_PASSKEY` | write | High | Write-only command channel (see §6) |
| 56 | `997b6eca-111f-47e1-978f-c2f04e2f3e91` | `PACK_MODE_AND_PACK_STATUS` | 8 | High | Lock nibble, pack mode, 24-bit LE status flags, `u32 BE` pack RTC |
| 59 | `1d9e930a-3e4e-4852-b5c5-3a8cb5f9b86b` | `PACK_STATUS_ALERTS_AND_USER_LOCK_OUT` | 22 | High | 7-bit audio-alert mask, active lock type (`[1:3]`), schedule/delay payload (`[3:22]`) |
| 62 | `91ed7987-f6f0-4084-81a2-f4d9728ec61b` | `CUSTOM_DEVICE_NAME` | ≤15 | High | User-editable UTF-8 name, null-padded (defaults to pack serial) |
| 65 | `57d52fe9-6558-4052-a7fe-54f5371bf3e1` | `RETURN_VALUE_COMMAND_AND_PARAMETERS` | 11 | High | Last command response: opcode, status 1, status 2 |

---

## 3. Detailed Characteristic Layouts

### `66b6ec62-…` — `BATTERY_PACK_CURRENT_STATE` (17 bytes, High)

| Offset | Type | Field | Unit / Range | Live Example (`16 5098 0006f23f 04 0011d685 00000000 02`) |
|---:|---|---|---|---|
| `0` | `i8` | `temperature_c` | °C (signed byte) | `22` °C (`71.6` °F) |
| `1..2` | `i16 BE` | `pack_voltage_v` | mV (`/ 1000` = V) | `20632` mV (`20.632` V) |
| `3..6` | `i32 BE` | `total_amp_hours` | A·s (`/ 3600` = Ah) | `455231` A·s (`126.45` Ah) |
| `7` | `i8` | `fuel_gauge_leds` | LEDs (`0..4`) | `4` |
| `8..11` | `i32 BE` | `total_hours_used` | s (`/ 3600` = h) | `1169029` s (`324.73` h) |
| `12..15` | `i32 BE` | `measured_current` | mA (signed 32-bit; verified `266` mA live on LED worklight at `20.579` V) | `0` (idle) / `266` (load) |
| `16` | `u8` | `charge_taper_current` | `0..255` (CC `>= 240`, CV `< 240`) | `2` |

### `997b6eca-…` — `PACK_MODE_AND_PACK_STATUS` (8 bytes, High)

| Offset | Type | Field | Decoding |
|---:|---|---|---|
| `0` (hi 4b) | `u4` | `pack_lock_nibble` | `(b[0] >> 4) & 0x0f` |
| `0` (lo 4b) | `u4` | `pack_mode` | `b[0] & 0x0f` (`charging = (pack_mode == 2)`) |
| `1..3` | `u24 LE` | `pack_status_flags` | `b[1] \| (b[2] << 8) \| (b[3] << 16)` |
| `4..7` | `u32 BE` | `battery_clock` | Unix seconds UTC |

**Pack mode values:**
- `1`: `idle` (Ready / Full)
- `2`: `charging`
- `3`: `discharging`
- `5`: `protection_lockout` (specific cause in `pack_status_flags`)
- `7`: `defective`

**Pack status bitfield (bit test `(flags >> bit) & 1 == 1`):**

| Bit | Flag | Bit | Flag |
|---:|---|---:|---|
| 0 | `OVER_TEMP_SHUT_DOWN` | 11 | `CELL_IMBALANCE` |
| 1 | `HIGH_TEMPERATURE_STORAGE_ALERT` | 12 | `SEVERE_CELL_IMBALANCE` |
| 2 | `PACK_TOO_HOT_TO_CHARGE` | 13 | `OVER_CURRENT_PROTECTION` |
| 3 | `UNDER_TEMPERATURE_PROTECTION` | 14 | `ASLEEP` |
| 4 | `LOW_TEMPERATURE_STORAGE_ALERT` | 15 | `UNLOCK_LOAD_DETECTION_PROTECTION_LOCKOUT` |
| 5 | `PACK_TOO_COLD_TO_CHARGE` | 16 | `USER_LOCK_OUT` |
| 6 | `RESERVED_1` | 17 | `OTHER_ERROR` |
| 7 | `PACK_SOC_BELOW_10` | 18 | `OTHER_FAILURE` |
| 8 | `DEEP_DISCHARGE_ALERT` | 19 | `RESERVED_2` |
| 9 | `UNDER_VOLTAGE_SHUTDOWN` | 20 | `TOTAL_USAGE_DURING_LOCK` |
| 10 | `CHARGE_COMPLETE` | | |

### `1d9e930a-…` — `PACK_STATUS_ALERTS_AND_USER_LOCK_OUT` (22 bytes, High)

- **Byte `0` (`audio_alerts`):** 7-bit audio-alert enable bitmask:
  - bit 0: `BELOW_10_PERCENT`
  - bit 1: `LOCK_OUT`
  - bit 2: `NEEDS_CHARGE`
  - bit 3: `DONE_CHARGING`
  - bit 4: `DEEP_DISCHARGE`
  - bit 5: `LOST_BLUETOOTH`
  - bit 6: `BLUETOOTH_REESTABLISHED`
- **Bytes `1..2` (`lock_type`):**
  - `b[1] == 1 and b[2] == 1` → `MANUAL`
  - `b[1] == 2 and b[2] == 1` → `PROXIMITY`
  - `b[1] == 3` → `DELAYED` (`[2:6]` `u32 BE` Unix lock timestamp)
  - `b[1] == 4` → `SCHEDULED` (20-byte bit-packed weekly schedule)
  - otherwise → `NONE`

### `d3bbe6b2-…` (`EDR_DATA`) & `283a0cc8-…` (`AMP_TRACE_DATA`) (High)

- A 1-byte `0x00` payload indicates idle / no buffered record.
- When length `>= 4`, bytes `b0..b3` unpack as:
  - `record_number` (22 bits) = `((b2 & 0x3f) << 16) | (b1 << 8) | b0`
  - `message_type` (10 bits) = `(b3 << 2) | (b2 >> 6)`
  - High-priority message types: `{0x001, 0x011, 0x200, 0x201, 0x21c, 0x21d, 0x21e}`.

### `57d52fe9-…` — `RETURN_VALUE_COMMAND_AND_PARAMETERS` (High)

- `b[0]`: command opcode.
- `b[1]`: status byte 1; `b[2]` (if `len >= 3`, else `b[1]`): status byte 2.
- **Status codes:** `0` `SUCCESS`, `1` `RESERVED`, `5` `FEATURE_NOT_SUPPORTED`, `6` `INVALID_RTC_VALUE`, `7` `INVALID_PASSKEY`, `8` `COMMAND_RECEIVED_MCU_NOTIFIED`, `10` `PASSKEY_IS_DEFINED`, `11` `PASSKEY_IS_NOT_DEFINED`, `0xfe` `FAILURE`.

---

## 4. Inferred Multi-Field Characteristics

- **`f9d8f84e-…` (`VOLTAGE_CURRENT_TEMPERATURE_SHUT_DOWN`, 16 bytes):**
  - **High:** `[14:16]` `i16 BE` = `total_charge_cycles`.
  - **Low (inferred):** `[0:14]` appears to be 7 × `u16 BE` event/shutdown counters (e.g. `[12, 0, 0, 0, 0, 0, 3]` on Pack A, `[0, 0, 0, 0, 3, 0, 2]` on Pack B).
- **`bb22501e-…` (`MINIMUM_PACK_TEMPERATURE`, 14 bytes):**
  - **High:** `[10:14]` `u32 BE` = `last_charged` Unix timestamp.
  - **Medium (inferred):** `[0]` `i8` min pack temp (°C) + `[1:5]` `u32 BE` timestamp; `[5]` `i8` max pack temp (°C) + `[6:10]` `u32 BE` timestamp (`5 °C`/`50 °C` on Pack A; `5 °C`/`41 °C` on Pack B).
- **`087c88a6-…` (`MAXIMUM_CELL_VOLTAGE_CHARGE`, 30 bytes)** & **`cd0447e8-…` (`MINIMUM_CELL_VOLTAGE_DISCHARGE`, 30 bytes):**
  - **Medium (inferred):** 5 records of `(u16 BE mV, u32 BE Unix s)`. Multi-pack capture confirms each cell tracks its own independent peak timestamp (on Pack B, Cells 1–4 peaked on `2022-05-02T00:31:05Z` while Cell 5 peaked on `2022-12-10T00:32:04Z`).
- **`e4f26ee3-…` (`TOTAL_DISCHARGE_CYCLES_ON_PACK`, 14 bytes):**
  - **Medium (inferred):** `[0:4]` `u32 BE` discharge cycles (`30` vs. `34` charge cycles on Pack A; `22` vs. `26` on Pack B) followed by 5 × `u16 BE` pack mV samples.
- **`48aef074-…` (`TIME_BETWEEN_CHARGES`, 12 bytes):**
  - **Medium / Low (inferred across two packs):**
    - `[0:4]` `u32 BE`: longest gap between charges in seconds (`107,360,023 s` ≈ `1242.6 d` on Pack A; `104,862,487 s` ≈ `1213.7 d` on Pack B).
    - `[4:8]` `u32 BE`: last charge-start Unix timestamp (precedes `last_charged` by 61.7 min on Pack A and 33.0 min on Pack B).
    - `[8:12]` `u32 BE`: cumulative time between charges in seconds (`238,765,272 s` ≈ `2763.5 d` on Pack A; `238,903,224 s` ≈ `2765.1 d` on Pack B — matching `last_charged - first_charged` minus total charger dwell time on both packs).
- **`5a11c2c8-…` (`OCTANE_TOOL_INFO`, 40 bytes):**
  - **Medium (inferred from live capture):** Null-padded ASCII string formatted as `<a_int>|<b_int>|<tool_model>` (all zero on Pack A; `0|0|R860443` on Pack B, where `R860443` is the RIDGID 18V OCTANE Brushless Compact Router).

---

## 5. Derived Curves & Thresholds

### Display SoC Curve (5S Li-ion, strict `voltage_mV > threshold`)

| Threshold (mV) | Label | Threshold (mV) | Label |
|---:|---|---:|---|
| `> 20464` | `FULL` | `> 18667` | `50%` |
| `> 20388` | `90%` | `> 18439` | `45%` |
| `> 20284` | `85%` | `> 18197` | `40%` |
| `> 20045` | `80%` | `> 17913` | `35%` |
| `> 19769` | `75%` | `> 17597` | `30%` |
| `> 19545` | `70%` | `> 17417` | `25%` |
| `> 19244` | `65%` | `> 16899` | `20%` |
| `> 19074` | `60%` | `<= 16899` | `Charge Now` |
| `> 18880` | `55%` | | |

### Temperature Display Ranges
- `°F = °C * 1.8 + 32`: `< 55 °F` (`< 12.8 °C`) = Cold, `55–149.9 °F` = Normal, `>= 150 °F` (`>= 65.6 °C`) = Hot.

---

## 6. Command Channel (`e50a1b8a-dddd-4b88-a75d-54d24d69efa4`)

### Transport & Framing
- **MTU:** `USER_DEFINED_NAME` (24 B) and `SCHEDULED_LOCK_UNLOCK` (30 B) exceed the default 20-byte BLE ATT MTU; the link must negotiate MTU `>= 33` (typically 54 B or higher).
- **Wake handshake (`0x00`):** Optional 11-byte wake packet `0x00` + 10-byte ASCII wake string (`0048455920524944474944`) written to `e50a1b8a-…` on connect.
- **Standard framing:**
  - Unprotected commands: `[opcode (1B)] [0x00 × 8] [args…]`
  - Passkey-protected commands: `[opcode (1B)] [passkey (8B)] [args…]` (passkey is 8 bytes; `0x00 × 8` when no passkey is defined on the pack)
- **Responses:** Subscribe to notifications on `57d52fe9-6558-4052-a7fe-54f5371bf3e1` before writing (or read it after the write). Status `0x08` (`COMMAND_RECEIVED_MCU_NOTIFIED`) may arrive first, followed by `0x00` (`SUCCESS`) or an error code.

### Command Opcodes & Byte Layouts

| Opcode | Name | Protected? | Payload after 8B passkey | Total Len | Notes |
|---:|---|---|---|---|---|
| `0x01` | `SET_NEW_PASSKEY` | Yes | `new_passkey (8B)` | 17 B | `0x00 × 8` as `new_passkey` clears the passkey. |
| `0x02` | `USER_DEFINED_NAME` | No | `utf8_name` zero-padded to 15 B | 24 B | Max 15 UTF-8 bytes. |
| `0x03` | `USER_LOCKOUT` | Yes | `[lock_mode (1B)] [mode_args…]` | 11 / 14 / 30 B | See Lock Modes below. |
| `0x04` | `PACK_STATUS_ALERTS` | Yes | `alert_mask (1B)` | 10 B | 7-bit mask (`0x00` disables all). |
| `0x05` | `LOCATE_BATTERY` | Yes | `mode (1B)` | 10 B | `0`=off, `1`=audio, `2`=visual, `3`=both. |
| `0x06` | `SYNC_RTC` | Yes | `unix_epoch_s (u32 BE)` | 13 B | Sets battery UTC RTC. |
| `0x07` | `REQUEST_EDR_AMP_TRACE_RECORDS` | No | `[subcmd (1B)] [start_record (u24 BE)]` | 13 B | Subcmd: `1`=EDR priority, `2`=EDR non-priority, `3`=last amp trace, `4`=amp traces. Streams notifications on `d3bbe6b2` (1–2) or `283a0cc8` (3–4). |
| `0x08` | `IS_PASSKEY_DEFINED` | No | *(none)* | 9 B | Response status: `10`=`PASSKEY_IS_DEFINED`, `11`=`PASSKEY_IS_NOT_DEFINED`. |

### `USER_LOCKOUT` (`0x03`) Mode Payloads
- **Unlock / Disable all locks:** `0x01 0x00` (11 B total)
- **Manual lock:** `0x01 0x01` (11 B total)
- **Proximity lock:** `0x02 0x01` (11 B total)
- **Delayed lock:** `0x03` + `u32 BE` Unix lock timestamp (14 B total)
- **Scheduled lock:** `0x04` + 20-byte bit-packed weekly schedule (30 B total):
  - Up to 14 rules (lock + unlock per weekday; Sunday=`0` … Saturday=`6`).
  - Each rule is 11 bits: `rev(bin(action, 2)) + rev(bin(day, 3)) + rev(bin(utc_half_hour, 6))`, where `action` is `1` (lock) or `2` (unlock) and `utc_half_hour` is `0..47` (`utc_hour * 2 + utc_min // 30`).
  - Concatenate all rules, right-pad with `'0'` to 160 bits, reverse the 160-bit string, split into twenty 8-bit chunks, reverse the chunk list, and convert each 8-bit chunk to a byte.

<!-- <FILE>docs/PROTOCOL.md</FILE> - <DESC>BLE GATT protocol specification for RIDGID 18V OCTANE Bluetooth batteries with explicit confidence levels.</DESC> -->
<!-- <VERS>END OF VERSION: 0.4.0</VERS> -->
