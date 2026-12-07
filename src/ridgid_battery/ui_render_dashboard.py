# <FILE>src/ridgid_battery/ui_render_dashboard.py</FILE> - <DESC>Render a self-contained HTML5 + inline SVG web dashboard for RIDGID battery snapshots.</DESC>
# <VERS>VERSION: 0.4.0</VERS>
# <WCTX>GATT write/control slice: add safe live-mode Controls panel in server mode while keeping static HTML read-only.</WCTX>
# <CLOG>Added optional live-mode Controls card (locate, sync RTC, rename, alerts, passkey check) and kept lock/passkey hidden unless explicitly enabled.</CLOG>
from html import escape

from ridgid_battery.col_address import format_address
from ridgid_battery.col_decode_ridgid import AUDIO_ALERT_BITS, PACK_STATUS_BITS
from ridgid_battery.col_snapshot_json import iso_utc
from ridgid_battery.dto_decoded import DecodedField
from ridgid_battery.fnc_load_snapshots import StoredSnapshot

_CONF_LABELS = {"high": "HIGH", "medium": "MED", "low": "LOW", "unknown": "?"}

_CSS = """
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
  color: var(--foreground, #e8edf2);
  line-height: 1.45;
}
.dash { display: flex; flex-direction: column; gap: 14px; max-width: 1080px; margin: 0 auto; }
.topbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.tabs { display: flex; flex-wrap: wrap; gap: 8px; }
.tab {
  display: inline-flex; align-items: center; gap: 8px; padding: 7px 12px;
  border-radius: var(--radius, 8px); border: 1px solid var(--border, #2b323d);
  background: var(--card, #171b22); color: var(--foreground, #e8edf2);
  font-size: 13px; text-decoration: none; cursor: pointer;
}
.tab.active { border-color: var(--primary, #f26522); box-shadow: 0 0 0 1px var(--primary, #f26522); }
.tab .sub { color: var(--muted-foreground, #94a0b0); font-family: var(--font-mono, ui-monospace, monospace); font-size: 11px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.btn {
  padding: 7px 12px; border-radius: var(--radius, 8px); border: 1px solid var(--border, #2b323d);
  background: var(--secondary, #232934); color: var(--foreground, #e8edf2);
  font-size: 12px; font-weight: 600; cursor: pointer;
}
.btn.primary { background: var(--primary, #f26522); color: var(--primary-foreground, #fff); border-color: transparent; }
.btn:disabled { opacity: 0.55; cursor: wait; }
.status-msg { font-size: 12px; color: var(--muted-foreground, #94a0b0); }
.card {
  background: var(--card, #171b22); border: 1px solid var(--border, #2b323d);
  border-radius: var(--radius, 10px); padding: 16px;
}
.header-card { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 12px; }
.title-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.title { font-size: 19px; font-weight: 700; margin: 0; }
.meta { display: flex; flex-wrap: wrap; gap: 8px 16px; margin-top: 6px; font-size: 12px; color: var(--muted-foreground, #94a0b0); }
.mono { font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace); }
.pill {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  font-size: 11px; font-weight: 600; border: 1px solid var(--border, #2b323d);
  background: var(--secondary, #222833); color: var(--foreground, #e8edf2);
}
.pill.ok { color: var(--success, #22c55e); border-color: color-mix(in srgb, var(--success, #22c55e) 45%, transparent); }
.pill.warn { color: var(--warning, #f59e0b); border-color: color-mix(in srgb, var(--warning, #f59e0b) 45%, transparent); }
.pill.bad { color: var(--destructive, #ef4444); border-color: color-mix(in srgb, var(--destructive, #ef4444) 45%, transparent); }
.pill.info { color: var(--info, #38bdf8); border-color: color-mix(in srgb, var(--info, #38bdf8) 45%, transparent); }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
.kpi-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted-foreground, #94a0b0); }
.kpi-val { font-size: 24px; font-weight: 700; margin-top: 4px; font-variant-numeric: tabular-nums; }
.kpi-sub { font-size: 12px; color: var(--muted-foreground, #94a0b0); margin-top: 4px; }
.leds { display: flex; gap: 5px; margin-top: 8px; }
.led { height: 8px; flex: 1; border-radius: 3px; background: var(--secondary, #252c37); border: 1px solid var(--border, #2f3744); }
.led.on { background: var(--success, #22c55e); border-color: transparent; }
.charts { display: grid; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr)); gap: 12px; }
.section-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
.section-title { font-size: 13px; font-weight: 700; margin: 0; letter-spacing: 0.02em; }
.section-note { font-size: 11px; color: var(--muted-foreground, #94a0b0); }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; }
.kv-list { display: grid; grid-template-columns: auto 1fr; gap: 6px 14px; font-size: 12.5px; margin: 0; }
.kv-list dt { color: var(--muted-foreground, #94a0b0); }
.kv-list dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
.flags { display: flex; flex-wrap: wrap; gap: 6px; }
.flag {
  font-size: 10.5px; padding: 3px 7px; border-radius: 6px;
  border: 1px solid var(--border, #2b323d); color: var(--muted-foreground, #7d8897);
  background: transparent; font-family: var(--font-mono, ui-monospace, monospace);
}
.flag.active {
  color: var(--destructive, #ef4444); font-weight: 700;
  border-color: var(--destructive, #ef4444);
  background: var(--destructive-surface, rgba(239, 68, 68, 0.12));
}
.flag.active-ok {
  color: var(--success, #22c55e); font-weight: 700;
  border-color: var(--success, #22c55e);
}
details summary { cursor: pointer; font-size: 13px; font-weight: 600; color: var(--foreground, #e8edf2); }
.raw-wrap { overflow-x: auto; margin-top: 10px; }
table { width: 100%; border-collapse: collapse; font-size: 11.5px; }
th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--border, #2b323d); vertical-align: top; }
th { color: var(--muted-foreground, #94a0b0); font-weight: 600; }
.scan-results { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 8px; }
.panel { display: none; flex-direction: column; gap: 14px; }
.panel.active { display: flex; }
.swatch { display: inline-block; width: 8px; height: 8px; border-radius: 2px; vertical-align: middle; margin-right: 3px; }
.ctrl-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 8px; }
.ctrl-input {
  background: transparent; color: var(--foreground, #e8edf2);
  border: 1px solid var(--border, #2b323d); border-radius: 8px;
  padding: 5px 9px; font-size: 12px; font-family: inherit;
}
.ctrl-check { display: inline-flex; align-items: center; gap: 4px; font-size: 11px; color: var(--muted-foreground, #94a0b0); }
.btn.danger { border-color: var(--destructive, #ef4444); color: var(--destructive, #ef4444); }
"""

_JS_SWITCH = """
function selectBattery(addr) {
  document.querySelectorAll('.panel').forEach(p => p.classList.toggle('active', p.dataset.addr === addr));
  document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.addr === addr));
}
"""

_JS_LIVE = """
async function runScan() {
  const btn = document.getElementById('btn-scan');
  const msg = document.getElementById('live-msg');
  const box = document.getElementById('scan-results');
  btn.disabled = true;
  msg.textContent = 'Scanning BLE (10s)...';
  box.innerHTML = '';
  try {
    const res = await fetch('/api/scan', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({seconds: 10})
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    const devs = data.devices || [];
    msg.textContent = devs.length ? `Found ${devs.length} RIDGID battery(s)` : 'No RIDGID batteries heard (wake pack by pressing fuel-gauge button)';
    devs.forEach(d => {
      const b = document.createElement('button');
      b.className = 'btn';
      b.textContent = `Read ${d.name || 'RIDGID'} (${d.address}, ${d.best_rssi} dBm)`;
      b.onclick = () => runRead(d.address);
      box.appendChild(b);
    });
  } catch (e) {
    msg.textContent = 'Scan error: ' + e.message;
  } finally {
    btn.disabled = false;
  }
}
async function runRead(address) {
  const btn = document.getElementById('btn-read');
  const msg = document.getElementById('live-msg');
  if (btn) btn.disabled = true;
  msg.textContent = `Reading ${address}...`;
  try {
    const res = await fetch('/api/read', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({address})
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    window.location.href = '/?address=' + encodeURIComponent(data.address);
  } catch (e) {
    msg.textContent = 'Read error: ' + e.message;
    if (btn) btn.disabled = false;
  }
}
async function postControl(path, payload, label) {
  const msg = document.getElementById('live-msg');
  msg.textContent = label + '...';
  try {
    const res = await fetch(path, {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    msg.textContent = `${label}: ${data.status || 'OK'}`;
  } catch (e) {
    msg.textContent = `${label} error: ${e.message}`;
  }
}
function ctrlPasskey(addr) {
  const el = document.getElementById('pk-' + addr);
  return el ? el.value : '';
}
function runLocate(addr, mode) {
  postControl('/api/locate', {address: addr, mode, passkey: ctrlPasskey(addr)}, 'Locate ' + mode);
}
function runSyncRtc(addr) {
  postControl('/api/sync-rtc', {address: addr, passkey: ctrlPasskey(addr)}, 'Sync RTC');
}
function runCheckPasskey(addr) {
  postControl('/api/check-passkey', {address: addr}, 'Check passkey');
}
function runRename(addr) {
  const el = document.getElementById('name-' + addr);
  postControl('/api/rename', {address: addr, name: el ? el.value : ''}, 'Rename');
}
function runSaveAlerts(addr) {
  const checks = document.querySelectorAll(`input[name="alert-${addr}"]:checked`);
  const alerts = Array.from(checks).map(c => c.value);
  postControl('/api/alerts', {address: addr, alerts, passkey: ctrlPasskey(addr)}, 'Save alerts');
}
function runDangerousLock(addr, mode) {
  if (mode !== 'unlock') {
    const typed = window.prompt(
      'WARNING: Locking disables battery output and there is NO physical factory-reset button. Type LOCK to confirm:'
    );
    if (typed !== 'LOCK') return;
  }
  postControl('/api/lock', {address: addr, mode, confirm: true, passkey: ctrlPasskey(addr)}, 'Lock ' + mode);
}
"""


def _field_map(fields: list[DecodedField]) -> dict[str, DecodedField]:
    return {f.key: f for f in fields}


def _val(fm: dict[str, DecodedField], key: str, default: str = "—") -> str:
    f = fm.get(key)
    if f is None or f.value is None:
        return default
    if isinstance(f.value, float):
        return f"{f.value:.2f}" if f.unit in {"Ah", "h"} else f"{f.value:.3f}"
    if isinstance(f.value, list):
        return ", ".join(str(x) for x in f.value)
    return str(f.value)


def _num(fm: dict[str, DecodedField], key: str) -> float | None:
    f = fm.get(key)
    if f is None or isinstance(f.value, bool) or not isinstance(f.value, (int, float)):
        return None
    return float(f.value)


def _temp_badge(temp_c: float | None) -> tuple[str, str]:
    if temp_c is None:
        return ("Unknown", "")
    temp_f = temp_c * 1.8 + 32.0
    if temp_f < 55.0:
        return (f"{temp_f:.1f} °F · Cold (<55 °F)", "info")
    if temp_f >= 150.0:
        return (f"{temp_f:.1f} °F · Hot (≥150 °F)", "bad")
    return (f"{temp_f:.1f} °F · Normal", "ok")


def _render_cell_extremes_svg(fm: dict[str, DecodedField]) -> str:
    max_v = [_num(fm, f"cell_{i}_max_v") for i in range(1, 6)]
    min_v = [_num(fm, f"cell_{i}_min_v") for i in range(1, 6)]
    if not all(v is not None for v in max_v) and not all(v is not None for v in min_v):
        return '<div class="section-note">No cell voltage records in snapshot.</div>'
    w, h = 440, 185
    pad_l, pad_r, pad_t, pad_b = 38, 12, 20, 28
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    y_min, y_max = 1.5, 4.4

    def y_of(v: float) -> float:
        clamped = max(y_min, min(y_max, v))
        return pad_t + plot_h * (1.0 - (clamped - y_min) / (y_max - y_min))

    parts = [
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" role="img" aria-label="Per-cell max and min voltages">'
    ]
    for tick in (2.0, 3.0, 4.0):
        ty = y_of(tick)
        parts.append(
            f'<line x1="{pad_l}" y1="{ty:.1f}" x2="{w - pad_r}" y2="{ty:.1f}" '
            'stroke="var(--border, #2b323d)" stroke-dasharray="3 3" />'
            f'<text x="{pad_l - 6}" y="{ty + 3.5:.1f}" text-anchor="end" font-size="10" '
            f'fill="var(--muted-foreground, #94a0b0)">{tick:.1f}V</text>'
        )
    slot = plot_w / 5
    bar_w = 22
    for i in range(5):
        cx = pad_l + slot * (i + 0.5)
        vmax = max_v[i]
        vmin = min_v[i]
        if vmax is not None:
            y = y_of(vmax)
            bh = (pad_t + plot_h) - y
            bx = cx - bar_w - 2
            parts.append(
                f'<rect x="{bx:.1f}" y="{y:.1f}" width="{bar_w}" height="{bh:.1f}" rx="3" '
                'fill="var(--chart-1, #f26522)" />'
                f'<text x="{bx + bar_w / 2:.1f}" y="{y - 4:.1f}" text-anchor="middle" font-size="9.5" '
                f'fill="var(--foreground, #e8edf2)">{vmax:.3f}</text>'
            )
        if vmin is not None:
            y = y_of(vmin)
            bh = (pad_t + plot_h) - y
            bx = cx + 2
            color = "var(--destructive, #ef4444)" if vmin < 2.0 else "var(--chart-2, #38bdf8)"
            parts.append(
                f'<rect x="{bx:.1f}" y="{y:.1f}" width="{bar_w}" height="{bh:.1f}" rx="3" fill="{color}" />'
                f'<text x="{bx + bar_w / 2:.1f}" y="{y - 4:.1f}" text-anchor="middle" font-size="9.5" '
                f'fill="var(--foreground, #e8edf2)">{vmin:.3f}</text>'
            )
        parts.append(
            f'<text x="{cx:.1f}" y="{h - 8}" text-anchor="middle" font-size="10.5" '
            f'fill="var(--muted-foreground, #94a0b0)">Cell {i + 1}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _render_pack_samples_svg(fm: dict[str, DecodedField]) -> str:
    field = fm.get("pack_samples_v")
    if field is None or not isinstance(field.value, list):
        return '<div class="section-note">No pack voltage samples in snapshot.</div>'
    vals = [
        float(x) for x in field.value if isinstance(x, (int, float)) and not isinstance(x, bool)
    ]
    if len(vals) < 2:
        return '<div class="section-note">Insufficient samples for chart.</div>'
    w, h = 440, 155
    pad_l, pad_r, pad_t, pad_b = 52, 26, 22, 26
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    lo, hi = min(vals), max(vals)
    span = max(hi - lo, 0.05)
    y_min = lo - span * 0.25
    y_max = hi + span * 0.25

    def xy(idx: int, v: float) -> tuple[float, float]:
        x = pad_l + plot_w * (idx / (len(vals) - 1))
        y = pad_t + plot_h * (1.0 - (v - y_min) / (y_max - y_min))
        return x, y

    pts = [xy(i, v) for i, v in enumerate(vals)]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{pts[0][0]:.1f},{pad_t + plot_h:.1f} {poly} {pts[-1][0]:.1f},{pad_t + plot_h:.1f}"
    parts = [
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" role="img" aria-label="Pack voltage samples">',
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{w - pad_r}" y2="{pad_t}" stroke="var(--border, #2b323d)" stroke-dasharray="3 3" />',
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" stroke="var(--border, #2b323d)" />',
        f'<text x="{pad_l - 6}" y="{pad_t + 3}" text-anchor="end" font-size="10" fill="var(--muted-foreground, #94a0b0)">{y_max:.2f}V</text>',
        f'<text x="{pad_l - 6}" y="{pad_t + plot_h + 3}" text-anchor="end" font-size="10" fill="var(--muted-foreground, #94a0b0)">{y_min:.2f}V</text>',
        f'<polygon points="{area}" fill="var(--chart-3, #22c55e)" fill-opacity="0.14" />',
        f'<polyline points="{poly}" fill="none" stroke="var(--chart-3, #22c55e)" stroke-width="2.2" />',
    ]
    for i, ((x, y), v) in enumerate(zip(pts, vals, strict=True)):
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="var(--chart-3, #22c55e)" />'
            f'<text x="{x:.1f}" y="{y - 8:.1f}" text-anchor="middle" font-size="9.5" '
            f'fill="var(--foreground, #e8edf2)">{v:.3f}V</text>'
            f'<text x="{x:.1f}" y="{h - 8}" text-anchor="middle" font-size="10" '
            f'fill="var(--muted-foreground, #94a0b0)">S{i + 1}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _render_flags(fm: dict[str, DecodedField]) -> str:
    raw = fm.get("pack_status_flags")
    active = set(raw.value) if raw and isinstance(raw.value, list) else set()
    pills = []
    for name in PACK_STATUS_BITS:
        if name.startswith("RESERVED"):
            continue
        cls = "flag"
        if name in active:
            cls = "flag active-ok" if name == "CHARGE_COMPLETE" else "flag active"
        pills.append(f'<span class="{cls}">{escape(name)}</span>')
    return "".join(pills)


def _render_audio_alerts(fm: dict[str, DecodedField]) -> str:
    raw = fm.get("audio_alerts")
    active = set(raw.value) if raw and isinstance(raw.value, list) else set()
    return "".join(
        f'<span class="flag{" active-ok" if name in active else ""}">{escape(name)}</span>'
        for name in AUDIO_ALERT_BITS
    )


def _render_raw_rows(stored: StoredSnapshot) -> str:
    by_uuid: dict[str, list[DecodedField]] = {}
    for f in stored.fields:
        by_uuid.setdefault(f.uuid, []).append(f)
    rows = []
    for char in stored.snapshot.characteristics:
        fields = by_uuid.get(char.uuid, [])
        summary = ", ".join(
            f"{f.label}: {f.value}{(' ' + f.unit) if f.unit and f.value is not None else ''}"
            for f in fields[:3]
        )
        if len(fields) > 3:
            summary += f" (+{len(fields) - 3} more)"
        conf = _CONF_LABELS.get(fields[0].confidence, "?") if fields else "?"
        hex_val = "—" if char.value is None else char.value.hex()
        rows.append(
            "<tr>"
            f'<td class="mono">{char.handle}</td>'
            f'<td class="mono">{escape(char.uuid)}</td>'
            f"<td><span class='pill'>{escape(conf)}</span></td>"
            f"<td>{escape(summary)}</td>"
            f'<td class="mono">{escape(hex_val)}</td>'
            "</tr>"
        )
    return "\n".join(rows)


def _edr_summary(fm: dict[str, DecodedField]) -> str:
    if "edr_status" in fm:
        return _val(fm, "edr_status")
    return f"#{_val(fm, 'edr_record_number')} · {_val(fm, 'edr_message_type')}"


def _render_controls_card(
    addr: str, fm: dict[str, DecodedField], *, allow_dangerous_writes: bool
) -> str:
    cur_name = _val(fm, "custom_device_name", "")
    raw_alerts = fm.get("audio_alerts")
    active_alerts = (
        set(raw_alerts.value) if raw_alerts and isinstance(raw_alerts.value, list) else set()
    )
    checks = "".join(
        f'<label class="ctrl-check"><input type="checkbox" name="alert-{escape(addr)}" '
        f'value="{escape(a)}"{" checked" if a in active_alerts else ""} />{escape(a)}</label>'
        for a in AUDIO_ALERT_BITS
    )
    danger_html = (
        '<div class="ctrl-row">'
        '<span class="section-note">Dangerous (explicitly enabled):</span>'
        f"<button class=\"btn danger\" onclick=\"runDangerousLock('{escape(addr)}', 'manual')\">Manual Lock</button>"
        f"<button class=\"btn\" onclick=\"runDangerousLock('{escape(addr)}', 'unlock')\">Unlock</button>"
        "</div>"
        if allow_dangerous_writes
        else '<div class="section-note" style="margin-top:8px;">Lock &amp; passkey controls are disabled by default (no physical factory reset on pack).</div>'
    )
    return f"""
  <div class="card">
    <div class="section-head">
      <h2 class="section-title">Battery Controls</h2>
      <span class="section-note">Safe reversible commands</span>
    </div>
    <div class="ctrl-row">
      <button class="btn" onclick="runLocate('{escape(addr)}', 'audio')">Locate Audio</button>
      <button class="btn" onclick="runLocate('{escape(addr)}', 'visual')">Locate LED</button>
      <button class="btn" onclick="runLocate('{escape(addr)}', 'both')">Locate Both</button>
      <button class="btn" onclick="runLocate('{escape(addr)}', 'off')">Stop Locate</button>
      <button class="btn" onclick="runSyncRtc('{escape(addr)}')">Sync Clock (RTC)</button>
      <button class="btn" onclick="runCheckPasskey('{escape(addr)}')">Check Passkey</button>
    </div>
    <div class="ctrl-row">
      <input id="name-{escape(addr)}" class="ctrl-input mono" maxlength="15" value="{escape(cur_name)}" placeholder="Custom name (max 15)" />
      <button class="btn" onclick="runRename('{escape(addr)}')">Rename</button>
      <input id="pk-{escape(addr)}" class="ctrl-input mono" type="password" maxlength="20" placeholder="Passkey (blank if unset)" />
    </div>
    <div class="ctrl-row">{checks}<button class="btn" onclick="runSaveAlerts('{escape(addr)}')">Save Alerts</button></div>
    {danger_html}
  </div>"""


def _render_battery_panel(
    addr: str,
    history: list[StoredSnapshot],
    *,
    active: bool,
    live_api: bool,
    allow_dangerous_writes: bool = False,
) -> str:
    latest = history[-1]
    fm = _field_map(latest.fields)
    model = _val(fm, "model", "RIDGID Battery")
    cap = _val(fm, "rated_capacity_ah", "")
    cap_badge = f'<span class="pill info">{escape(cap)} Ah</span>' if cap else ""
    pack_serial = _val(fm, "pack_serial_dis", _val(fm, "custom_device_name"))
    mfg_date = _val(fm, "manufacture_date", "—")
    temp_c = _num(fm, "temperature_c")
    temp_sub, temp_cls = _temp_badge(temp_c)
    leds_num = int(_num(fm, "fuel_gauge_leds") or 0)
    led_html = "".join(f'<div class="led{" on" if i < leds_num else ""}"></div>' for i in range(4))
    flags_field = fm.get("pack_status_flags")
    flag_list = (
        flags_field.value if flags_field is not None and isinstance(flags_field.value, list) else []
    )
    flag_pill = (
        f'<span class="pill bad">{len(flag_list)} Active</span>'
        if flag_list
        else '<span class="pill ok">All Clear</span>'
    )
    lock_type = _val(fm, "lock_type", "NONE")
    lock_pill_cls = "ok" if lock_type == "NONE" else "warn"
    read_btn = (
        f'<button id="btn-read" class="btn primary" onclick="runRead(\'{escape(addr)}\')">Read Now</button>'
        if live_api
        else ""
    )
    return f"""
<section class="panel{" active" if active else ""}" data-addr="{escape(addr)}">
  <div class="card header-card">
    <div>
      <div class="title-row">
        <h1 class="title">{escape(latest.snapshot.device.name)} · {escape(model)}</h1>
        {cap_badge}
        {flag_pill}
        <span class="pill {lock_pill_cls}">Lock: {escape(lock_type)}</span>
      </div>
      <div class="meta">
        <span>MAC <strong class="mono">{escape(format_address(addr))}</strong></span>
        <span>Pack S/N <strong class="mono">{escape(pack_serial)}</strong></span>
        <span>Mfg <strong>{escape(mfg_date)}</strong></span>
        <span>HW <strong>{escape(_val(fm, "hardware_rev"))}</strong> · FW <strong class="mono">{escape(_val(fm, "firmware"))}</strong> · SW <strong class="mono">{escape(_val(fm, "software_rev"))}</strong></span>
        <span>Captured <strong class="mono">{escape(iso_utc(latest.captured))}</strong> ({len(history)} snapshot{"s" if len(history) != 1 else ""})</span>
      </div>
    </div>
    <div>{read_btn}</div>
  </div>

  <div class="kpis">
    <div class="card">
      <div class="kpi-label">Pack Voltage &amp; SoC</div>
      <div class="kpi-val">{escape(_val(fm, "pack_voltage_v"))} V</div>
      <div class="kpi-sub">SoC: <strong>{escape(_val(fm, "soc_estimate"))}</strong> · Fuel gauge {leds_num}/4</div>
      <div class="leds" aria-label="Fuel gauge LEDs">{led_html}</div>
    </div>
    <div class="card">
      <div class="kpi-label">Pack Temperature</div>
      <div class="kpi-val">{escape(_val(fm, "temperature_c"))} °C</div>
      <div class="kpi-sub"><span class="pill {temp_cls}">{escape(temp_sub)}</span></div>
    </div>
    <div class="card">
      <div class="kpi-label">Mode &amp; Current</div>
      <div class="kpi-val">{escape(_val(fm, "pack_mode"))}</div>
      <div class="kpi-sub">Charging: <strong>{escape(_val(fm, "charging"))}</strong> · Measured: <strong>{escape(_val(fm, "measured_current"))} mA</strong> · Taper: <strong>{escape(_val(fm, "charge_taper_current"))}</strong></div>
    </div>
    <div class="card">
      <div class="kpi-label">Lifetime Usage</div>
      <div class="kpi-val">{escape(_val(fm, "total_charge_cycles"))} cycles</div>
      <div class="kpi-sub">{escape(_val(fm, "discharge_cycles"))} discharge · {escape(_val(fm, "total_hours_used"))} h · {escape(_val(fm, "total_amp_hours"))} Ah</div>
    </div>
  </div>

  <div class="charts">
    <div class="card">
      <div class="section-head">
        <h2 class="section-title">Per-Cell Voltage Extremes (Recorded, Not Live)</h2>
        <span class="section-note">Max spread: <strong>{escape(_val(fm, "cell_max_spread_mv"))} mV</strong> · Min spread: <strong>{escape(_val(fm, "cell_min_spread_mv"))} mV</strong></span>
      </div>
      {_render_cell_extremes_svg(fm)}
      <div class="section-note"><span class="swatch" style="background:var(--chart-1, #f26522)"></span>Max charge (sum {escape(_val(fm, "cell_max_sum_v"))} V) · <span class="swatch" style="background:var(--chart-2, #38bdf8)"></span>Min discharge (<span class="swatch" style="background:var(--destructive, #ef4444)"></span>&lt; 2.0 V) · ts {escape(_val(fm, "cell_max_timestamp"))}</div>
    </div>
    <div class="card">
      <div class="section-head">
        <h2 class="section-title">Pack Voltage Samples (e4f26ee3)</h2>
        <span class="section-note">5 recorded samples · Discharge cycles: <strong>{escape(_val(fm, "discharge_cycles"))}</strong></span>
      </div>
      {_render_pack_samples_svg(fm)}
      <div class="section-note">5 recorded pack voltage samples alongside discharge cycle counter.</div>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <div class="section-head">
        <h2 class="section-title">History, Clock &amp; Diagnostics</h2>
        <span class="section-note">Decoded protocol fields</span>
      </div>
      <dl class="kv-list">
        <dt>First charged</dt><dd class="mono">{escape(_val(fm, "date_of_first_charge"))}</dd>
        <dt>Last charged</dt><dd class="mono">{escape(_val(fm, "last_charged"))}</dd>
        <dt>Charge gaps (max / total)</dt><dd class="mono">{escape(_val(fm, "tbc_max_gap_days"))} d / {escape(_val(fm, "tbc_cumulative_days"))} d</dd>
        <dt>Min / Max pack temp</dt><dd>{escape(_val(fm, "min_pack_temp_c"))} °C / {escape(_val(fm, "max_pack_temp_c"))} °C</dd>
        <dt>Last OCTANE tool</dt><dd class="mono">{escape(_val(fm, "last_octane_tool"))}</dd>
        <dt>Shutdown counters (raw)</dt><dd class="mono">[{escape(_val(fm, "shutdown_counters"))}]</dd>
        <dt>Battery RTC (UTC)</dt><dd class="mono">{escape(_val(fm, "battery_clock"))}</dd>
        <dt>RTC offset vs host</dt><dd class="mono">{escape(_val(fm, "battery_clock_offset_s"))} s</dd>
        <dt>EDR record / msg type</dt><dd class="mono">{escape(_edr_summary(fm))}</dd>
        <dt>Amp trace</dt><dd class="mono">{escape(_val(fm, "amp_trace_status"))}</dd>
        <dt>Last command</dt><dd class="mono">{escape(_val(fm, "last_command"))} → {escape(_val(fm, "last_command_status"))}</dd>
        <dt>Custom device name</dt><dd class="mono">{escape(_val(fm, "custom_device_name"))}</dd>
      </dl>
    </div>
    <div class="card">
      <div class="section-head">
        <h2 class="section-title">Pack Status Flags (24-bit LE)</h2>
        <span class="section-note mono">{escape(flags_field.note if flags_field else "—")}</span>
      </div>
      <div class="flags">{_render_flags(fm)}</div>
      <div class="section-head" style="margin-top:14px;">
        <h2 class="section-title">Audio Alerts Enabled</h2>
        <span class="section-note mono">{escape(fm["audio_alerts"].note if "audio_alerts" in fm else "—")}</span>
      </div>
      <div class="flags">{_render_audio_alerts(fm)}</div>
    </div>
  </div>
{(_render_controls_card(addr, fm, allow_dangerous_writes=allow_dangerous_writes) if live_api else "")}

  <div class="card">
    <details>
      <summary>Raw GATT Characteristics ({len(latest.snapshot.characteristics)} handles)</summary>
      <div class="raw-wrap">
        <table>
          <thead><tr><th>Handle</th><th>UUID</th><th>Conf</th><th>Decoded</th><th>Raw Hex</th></tr></thead>
          <tbody>{_render_raw_rows(latest)}</tbody>
        </table>
      </div>
    </details>
  </div>
</section>
"""


def render_dashboard(
    batteries: dict[str, list[StoredSnapshot]],
    *,
    selected: str | None = None,
    live_api: bool = False,
    allow_dangerous_writes: bool = False,
) -> str:
    """Render a self-contained HTML5 dashboard for all stored batteries."""
    addrs = list(batteries)
    active_addr = selected if selected in batteries else (addrs[0] if addrs else None)

    tabs = []
    for addr in addrs:
        latest = batteries[addr][-1]
        fm = _field_map(latest.fields)
        model = _val(fm, "model", "RIDGID")
        cls = "tab active" if addr == active_addr else "tab"
        tabs.append(
            f'<button class="{cls}" data-addr="{escape(addr)}" '
            f"onclick=\"selectBattery('{escape(addr)}')\">"
            f"<strong>{escape(model)}</strong>"
            f'<span class="sub">{escape(format_address(addr))}</span>'
            "</button>"
        )

    live_controls = (
        '<div class="actions">'
        '<button id="btn-scan" class="btn" onclick="runScan()">Scan BLE (10s)</button>'
        '<span id="live-msg" class="status-msg">Live mode (lock/passkey disabled)</span>'
        "</div>"
        if live_api
        else ""
    )

    if addrs:
        body = "".join(
            _render_battery_panel(
                addr,
                batteries[addr],
                active=(addr == active_addr),
                live_api=live_api,
                allow_dangerous_writes=allow_dangerous_writes,
            )
            for addr in addrs
        )
    else:
        body = (
            '<div class="card">'
            '<h2 class="section-title">No battery snapshots saved yet</h2>'
            '<p class="kpi-sub">Run <code class="mono">uv run ridgid-battery scan</code> and '
            '<code class="mono">uv run ridgid-battery read &lt;ADDRESS&gt;</code> (or press Scan BLE in server mode).</p>'
            "</div>"
        )

    topbar = (
        f'<div class="topbar"><div class="tabs">{"".join(tabs)}</div>{live_controls}</div>'
        if (len(tabs) > 1 or live_api)
        else ""
    )
    scan_box = '<div id="scan-results" class="scan-results"></div>' if live_api else ""
    script = _JS_SWITCH + (_JS_LIVE if live_api else "")

    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        "<title>RIDGID OCTANE Battery Dashboard</title>\n"
        f"<style>{_CSS}</style>\n"
        "</head>\n"
        "<body>\n"
        '<main class="dash">\n'
        f"{topbar}\n{scan_box}\n{body}\n"
        "</main>\n"
        f"<script>{script}</script>\n"
        "</body>\n"
        "</html>\n"
    )


# <FILE>src/ridgid_battery/ui_render_dashboard.py</FILE> - <DESC>Render a self-contained HTML5 + inline SVG web dashboard for RIDGID battery snapshots.</DESC>
# <VERS>END OF VERSION: 0.4.0</VERS>
