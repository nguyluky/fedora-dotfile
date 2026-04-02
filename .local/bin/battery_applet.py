#!/usr/bin/env python3
"""
⚡ Battery Applet for Linux
A sleek system tray battery manager with real-time monitoring,
notifications, and a beautiful popup dashboard.

Requirements:
    sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-appindicator3-0.1 libnotify-bin python3-cairo

Run:
    python3 battery_applet.py
"""

import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")

try:
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3

    HAS_INDICATOR = True
except (ValueError, ImportError):
    print("AppIndicator3 not found, falling back to Gtk.StatusIcon (no tray support on some desktops)")
    HAS_INDICATOR = False

HAS_INDICATOR = False  # Force disable AppIndicator3 to enable tooltip support

try:
    gi.require_version("Notify", "0.7")
    from gi.repository import Notify

    HAS_NOTIFY = True
except (ValueError, ImportError):
    HAS_NOTIFY = False

import math

import cairo
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

# ─────────────────────────────────────────────
#  Battery Data Reader
# ─────────────────────────────────────────────

POWER_SUPPLY_PATH = Path("/sys/class/power_supply")


class BatteryReader:
    def __init__(self):
        self.battery_path = self._find_battery()
        self.ac_path = self._find_ac()
        self._history = []  # (timestamp, percent)

    def _find_battery(self):
        for p in POWER_SUPPLY_PATH.iterdir():
            type_file = p / "type"
            if type_file.exists() and type_file.read_text().strip() == "Battery":
                return p
        return None

    def _find_ac(self):
        for p in POWER_SUPPLY_PATH.iterdir():
            type_file = p / "type"
            if type_file.exists() and type_file.read_text().strip() == "Mains":
                return p
        return None

    def _read(self, path, key, default=None):
        f = path / key
        try:
            return f.read_text().strip()
        except Exception:
            return default

    def get_info(self):
        if not self.battery_path:
            return self._dummy()

        status = self._read(self.battery_path, "status", "Unknown")
        capacity = int(self._read(self.battery_path, "capacity", "0"))

        # Energy values (uWh) or charge (uAh)
        energy_now = int(self._read(self.battery_path, "energy_now", "0") or 0)
        energy_full = int(self._read(self.battery_path, "energy_full", "0") or 0)
        energy_design = int(
            self._read(self.battery_path, "energy_full_design", "0") or 0
        )
        power_now = int(self._read(self.battery_path, "power_now", "0") or 0)

        # Fallback to charge-based
        if energy_full == 0:
            energy_now = int(self._read(self.battery_path, "charge_now", "0") or 0)
            energy_full = int(self._read(self.battery_path, "charge_full", "0") or 0)
            energy_design = int(
                self._read(self.battery_path, "charge_full_design", "0") or 0
            )
            current_now = int(self._read(self.battery_path, "current_now", "0") or 0)
            voltage_now = int(self._read(self.battery_path, "voltage_now", "0") or 0)
            power_now = (
                int(current_now * voltage_now / 1_000_000)
                if voltage_now
                else current_now
            )

        # Battery health
        health_pct = (
            round(energy_full / energy_design * 100, 1) if energy_design else None
        )

        # Time remaining estimate
        time_remaining = None
        if power_now > 0:
            if status == "Discharging":
                hrs = energy_now / power_now
            elif status == "Charging":
                hrs = (energy_full - energy_now) / power_now
            else:
                hrs = 0
            if hrs > 0:
                h = int(hrs)
                m = int((hrs - h) * 60)
                time_remaining = f"{h}h {m:02d}m"

        # AC adapter
        ac_online = False
        if self.ac_path:
            ac_online = self._read(self.ac_path, "online", "0") == "1"

        cycle_count = self._read(self.battery_path, "cycle_count", None)
        temp_raw = self._read(self.battery_path, "temp", None)
        temperature = round(int(temp_raw) / 10, 1) if temp_raw else None
        manufacturer = self._read(self.battery_path, "manufacturer", "Unknown")
        model = self._read(self.battery_path, "model_name", "Unknown")
        technology = self._read(self.battery_path, "technology", "Unknown")

        # History
        now = time.time()
        self._history.append((now, capacity))
        if len(self._history) > 60:
            self._history.pop(0)

        return {
            "present": True,
            "capacity": capacity,
            "status": status,
            "ac_online": ac_online,
            "energy_now_wh": round(energy_now / 1_000_000, 2),
            "energy_full_wh": round(energy_full / 1_000_000, 2),
            "power_w": round(power_now / 1_000_000, 2),
            "health_pct": health_pct,
            "time_remaining": time_remaining,
            "cycle_count": cycle_count,
            "temperature": temperature,
            "manufacturer": manufacturer,
            "model": model,
            "technology": technology,
            "history": list(self._history),
        }

    def _dummy(self):
        return {
            "present": False,
            "capacity": 0,
            "status": "Unknown",
            "ac_online": False,
            "energy_now_wh": 0,
            "energy_full_wh": 0,
            "power_w": 0,
            "health_pct": None,
            "time_remaining": None,
            "cycle_count": None,
            "temperature": None,
            "manufacturer": "N/A",
            "model": "N/A",
            "technology": "N/A",
            "history": [],
        }


# ─────────────────────────────────────────────
#  CSS Styles
# ─────────────────────────────────────────────

CSS = b"""
* {
    font-family: 'JetBrains Mono', 'Fira Code', 'Cascadia Code', 'Courier New', monospace;
}

window#popup {
    background: @theme_bg_color;
    color: @theme_fg_color;
}

#header {
    background-color: @theme_base_color;
    padding: 20px 24px 16px;
    border-bottom: 1px solid alpha(@theme_fg_color, 0.08);
}

#header-title {
    color: @theme_fg_color;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 3px;
}

#header-time {
    color: alpha(@theme_fg_color, 0.6);
    font-size: 10px;
    letter-spacing: 1px;
}

#body {
    padding: 20px 24px;
    background: @theme_bg_color;
}

#percent-label {
    font-size: 64px;
    font-weight: 900;
    color: @theme_fg_color;
}

#percent-unit {
    font-size: 22px;
    font-weight: 400;
    color: alpha(@theme_fg_color, 0.6);
    margin-top: 12px;
}

#status-badge {
    background: alpha(@theme_fg_color, 0.08);
    border-radius: 20px;
    padding: 4px 14px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 2px;
}

.badge-charging {
    color: @theme_selected_bg_color;
    border: 1px solid alpha(@theme_fg_color, 0.15);
}

.badge-discharging {
    color: @error_color;
    border: 1px solid alpha(@theme_fg_color, 0.15);
}

.badge-full {
    color: @success_color;
    border: 1px solid alpha(@theme_fg_color, 0.15);
}

.badge-unknown {
    color: alpha(@theme_fg_color, 0.55);
    border: 1px solid alpha(@theme_fg_color, 0.12);
}

#stat-card {
    background: alpha(@theme_fg_color, 0.04);
    border-radius: 10px;
    padding: 12px 16px;
    border: 1px solid alpha(@theme_fg_color, 0.1);
}

#stat-label {
    color: alpha(@theme_fg_color, 0.55);
    font-size: 9px;
    letter-spacing: 2px;
}

#stat-value {
    color: @theme_fg_color;
    font-size: 13px;
    font-weight: 700;
}

#time-remaining {
    color: @theme_selected_bg_color;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 1px;
}

#history-graph {
    background: alpha(@theme_fg_color, 0.04);
    border-radius: 10px;
    border: 1px solid alpha(@theme_fg_color, 0.1);
}

#history-label {
    color: alpha(@theme_fg_color, 0.55);
    font-size: 9px;
    letter-spacing: 2px;
}

#btn-close {
    background: alpha(@theme_fg_color, 0.08);
    color: alpha(@theme_fg_color, 0.7);
    border: 1px solid alpha(@theme_fg_color, 0.15);
    border-radius: 8px;
    padding: 6px 16px;
    font-size: 11px;
    letter-spacing: 1px;
}

#btn-close:hover {
    background: alpha(@theme_fg_color, 0.16);
    color: @theme_fg_color;
}

progress, trough {
    border-radius: 4px;
    min-height: 6px;
}

progressbar progress {
    background-color: @theme_selected_bg_color;
    border-radius: 4px;
}

progressbar trough {
    background-color: alpha(@theme_fg_color, 0.08);
    border-radius: 4px;
}
"""

# ─────────────────────────────────────────────
#  Helper
# ─────────────────────────────────────────────


def _lookup_theme_color(context, name, fallback):
    ok, color = context.lookup_color(name)
    return color if ok else fallback


def _theme_palette(context):
    fg = context.get_color(Gtk.StateFlags.NORMAL)
    bg = _lookup_theme_color(context, "theme_bg_color", fg)
    base = _lookup_theme_color(context, "theme_base_color", bg)
    accent = _lookup_theme_color(context, "theme_selected_bg_color", fg)
    success = _lookup_theme_color(context, "success_color", accent)
    warning = _lookup_theme_color(context, "warning_color", accent)
    error = _lookup_theme_color(context, "error_color", accent)
    return {
        "fg": fg,
        "bg": bg,
        "base": base,
        "accent": accent,
        "success": success,
        "warning": warning,
        "error": error,
    }


def get_battery_color(pct, status, palette):
    if status == "Charging":
        color = palette["accent"]
    elif pct > 60:
        color = palette["success"]
    elif pct > 30:
        color = palette["warning"]
    else:
        color = palette["error"]
    return (color.red, color.green, color.blue)


# ─────────────────────────────────────────────
#  Battery History Graph (Cairo DrawingArea)
# ─────────────────────────────────────────────


class BatteryHistoryGraph(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.history = []  # [(timestamp, percent)]
        self._palette = None
        self.set_size_request(320, 120)
        self.connect("draw", self._draw)

    def set_theme_palette(self, palette):
        self._palette = palette

    def update(self, history):
        self.history = history
        self.queue_draw()

    def _draw(self, widget, cr):
        if not self.history or len(self.history) < 2:
            return

        w = self.get_allocated_width()
        h = self.get_allocated_height()
        
        palette = self._palette or _theme_palette(self.get_style_context())
        
        # Padding
        pad_left = 35
        pad_right = 15
        pad_top = 15
        pad_bottom = 25
        
        graph_w = w - pad_left - pad_right
        graph_h = h - pad_top - pad_bottom
        
        # Background
        bg = palette["base"]
        cr.set_source_rgba(bg.red, bg.green, bg.blue, 0.3)
        cr.rectangle(0, 0, w, h)
        cr.fill()
        
        # Grid lines
        cr.set_line_width(1)
        cr.set_source_rgba(bg.red, bg.green, bg.blue, 0.5)
        for i in range(5):
            y = pad_top + (graph_h * i / 4)
            cr.move_to(pad_left, y)
            cr.line_to(pad_left + graph_w, y)
            cr.stroke()
        
        # Y-axis labels (0, 25, 50, 75, 100)
        fg = palette["fg"]
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.6)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(9)
        for i, val in enumerate([100, 75, 50, 25, 0]):
            y = pad_top + (graph_h * i / 4)
            cr.move_to(5, y + 4)
            cr.show_text(f"{val}%")
        
        # Data points
        if len(self.history) < 2:
            return
        
        # Normalize time range
        times = [t for t, _ in self.history]
        values = [v for _, v in self.history]
        time_min = min(times)
        time_max = max(times)
        time_range = time_max - time_min if time_max > time_min else 1
        
        # Calculate points
        points = []
        for timestamp, percent in self.history:
            x = pad_left + ((timestamp - time_min) / time_range) * graph_w
            y = pad_top + graph_h - (percent / 100 * graph_h)
            points.append((x, y))
        
        # Draw gradient area under the line
        if len(points) > 1:
            pattern = cairo.LinearGradient(0, pad_top, 0, pad_top + graph_h)
            accent = palette["accent"]
            pattern.add_color_stop_rgba(0, accent.red, accent.green, accent.blue, 0.3)
            pattern.add_color_stop_rgba(1, accent.red, accent.green, accent.blue, 0.0)
            
            cr.move_to(points[0][0], pad_top + graph_h)
            for x, y in points:
                cr.line_to(x, y)
            cr.line_to(points[-1][0], pad_top + graph_h)
            cr.close_path()
            cr.set_source(pattern)
            cr.fill()
        
        # Draw line
        cr.set_line_width(2.5)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        
        accent = palette["accent"]
        cr.set_source_rgba(accent.red, accent.green, accent.blue, 1.0)
        
        for i, (x, y) in enumerate(points):
            if i == 0:
                cr.move_to(x, y)
            else:
                cr.line_to(x, y)
        cr.stroke()
        
        # Draw points
        for x, y in points[-5::]:  # Only show last 5 points
            cr.arc(x, y, 3, 0, 2 * math.pi)
            cr.set_source_rgba(accent.red, accent.green, accent.blue, 1.0)
            cr.fill()
            cr.arc(x, y, 3, 0, 2 * math.pi)
            cr.set_source_rgba(1, 1, 1, 0.5)
            cr.set_line_width(1.5)
            cr.stroke()
        
        # Time labels
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.6)
        cr.set_font_size(8)
        
        # First timestamp
        if len(self.history) > 0:
            first_time = datetime.fromtimestamp(self.history[0][0]).strftime("%H:%M")
            cr.move_to(pad_left, h - 8)
            cr.show_text(first_time)
        
        # Last timestamp
        if len(self.history) > 1:
            last_time = datetime.fromtimestamp(self.history[-1][0]).strftime("%H:%M")
            text_extents = cr.text_extents(last_time)
            cr.move_to(pad_left + graph_w - text_extents.width, h - 8)
            cr.show_text(last_time)


# ─────────────────────────────────────────────
#  Battery Arc (Cairo DrawingArea)
# ─────────────────────────────────────────────


class BatteryArcWidget(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.pct = 0
        self.status = "Unknown"
        self._palette = None
        self.set_size_request(160, 160)
        self.connect("draw", self._draw)

    def set_theme_palette(self, palette):
        self._palette = palette

    def update(self, pct, status):
        self.pct = pct
        self.status = status
        self.queue_draw()

    def _draw(self, widget, cr):
        w = self.get_allocated_width()
        h = self.get_allocated_height()
        cx, cy = w / 2, h / 2
        radius = min(w, h) / 2 - 10
        ring_r = radius - 7

        start = math.pi * 0.75
        end = math.pi * 2.25

        palette = self._palette or _theme_palette(self.get_style_context())

        # Background ring
        cr.set_line_width(14)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        base = palette["base"]
        cr.set_source_rgba(base.red, base.green, base.blue, 0.35)
        cr.arc(cx, cy, ring_r, start, end)
        cr.stroke()

        # Progress arc
        progress = start + (end - start) * max(0, min(self.pct / 100, 1))
        r, g, b = get_battery_color(self.pct, self.status, palette)

        # Soft glow
        cr.set_line_width(18)
        cr.set_source_rgba(r, g, b, 0.10)
        cr.arc(cx, cy, ring_r, start, progress)
        cr.stroke()

        # Main arc
        cr.set_line_width(12)
        cr.set_source_rgba(r, g, b, 1.0)
        cr.arc(cx, cy, ring_r, start, progress)
        cr.stroke()

        # End dot
        if self.pct > 2:
            dx = cx + ring_r * math.cos(progress)
            dy = cy + ring_r * math.sin(progress)
            cr.arc(dx, dy, 5, 0, 2 * math.pi)
            cr.set_source_rgba(r, g, b, 1)
            cr.fill()

        # Charging bolt
        if self.status == "Charging":
            accent = palette["accent"]
            cr.set_source_rgba(accent.red, accent.green, accent.blue, 0.85)
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(24)
            cr.move_to(cx - 9, cy + 9)
            cr.show_text("Z")


# ─────────────────────────────────────────────
#  Popup Window
# ─────────────────────────────────────────────


class BatteryPopup(Gtk.Window):
    def __init__(self):
        super().__init__()
        self.set_name("popup")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        # pos at bottom right
        self.set_size_request(360, -1)
        self.connect("delete-event", self._on_delete_event)
        self.connect("focus-out-event", self._on_focus_out)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)

        self._apply_css()
        self._build_ui()
        self._theme_palette = _theme_palette(self.get_style_context())
        self.arc.set_theme_palette(self._theme_palette)
        self.history_graph.set_theme_palette(self._theme_palette)

    def _on_delete_event(self, *args):
        # Hide instead of destroying when the window is closed.
        self.hide()
        return True

    def _on_focus_out(self, *args):
        # Hide when focus is lost (click outside)
        self.hide()
        return False

    def _apply_css(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(root)

        # Header
        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header.set_name("header")
        title = Gtk.Label(label="BATTERY MONITOR")
        title.set_name("header-title")
        title.set_halign(Gtk.Align.START)
        self.time_label = Gtk.Label()
        self.time_label.set_name("header-time")
        self.time_label.set_halign(Gtk.Align.START)
        header.pack_start(title, False, False, 0)
        header.pack_start(self.time_label, False, False, 2)
        root.pack_start(header, False, False, 0)

        # Body
        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
        body.set_name("body")
        root.pack_start(body, True, True, 0)

        # Arc + percent row
        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        top_row.set_margin_bottom(16)
        body.pack_start(top_row, False, False, 0)

        self.arc = BatteryArcWidget()
        top_row.pack_start(self.arc, False, False, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        right.set_valign(Gtk.Align.CENTER)

        pct_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.pct_label = Gtk.Label(label="--")
        self.pct_label.set_name("percent-label")
        pct_unit = Gtk.Label(label="%")
        pct_unit.set_name("percent-unit")
        pct_unit.set_valign(Gtk.Align.END)
        pct_unit.set_margin_bottom(14)
        pct_row.pack_start(self.pct_label, False, False, 0)
        pct_row.pack_start(pct_unit, False, False, 0)
        right.pack_start(pct_row, False, False, 0)

        self.status_badge = Gtk.Label(label="UNKNOWN")
        self.status_badge.set_name("status-badge")
        self.status_badge.set_halign(Gtk.Align.START)
        right.pack_start(self.status_badge, False, False, 6)

        self.time_rem_label = Gtk.Label(label="")
        self.time_rem_label.set_name("time-remaining")
        self.time_rem_label.set_halign(Gtk.Align.START)
        right.pack_start(self.time_rem_label, False, False, 6)

        top_row.pack_start(right, True, True, 0)

        # Divider
        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep.set_margin_bottom(14)
        body.pack_start(sep, False, False, 0)

        # Stat Grid
        grid = Gtk.Grid()
        grid.set_column_spacing(10)
        grid.set_row_spacing(10)
        grid.set_margin_bottom(14)
        body.pack_start(grid, False, False, 0)

        self._stats = {}
        defs = [
            ("power", "POWER (W)", "—", 0, 0),
            ("health", "HEALTH", "—", 1, 0),
            ("energy", "ENERGY", "—", 0, 1),
            ("cycles", "CYCLES", "—", 1, 1),
            ("temp", "TEMPERATURE", "—", 0, 2),
            ("tech", "TECHNOLOGY", "—", 1, 2),
        ]
        for key, lbl_text, default, col, row in defs:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            card.set_name("stat-card")
            card.set_size_request(135, 52)
            lbl = Gtk.Label(label=lbl_text)
            lbl.set_name("stat-label")
            lbl.set_halign(Gtk.Align.START)
            val = Gtk.Label(label=default)
            val.set_name("stat-value")
            val.set_halign(Gtk.Align.START)
            card.pack_start(lbl, False, False, 0)
            card.pack_start(val, False, False, 0)
            grid.attach(card, col, row, 1, 1)
            self._stats[key] = val

        body_2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body_2.set_name("body")
        root.pack_start(body_2, False, False, 0)

        health_lbl = Gtk.Label(label="BATTERY HEALTH")
        health_lbl.set_name("stat-label")
        health_lbl.set_halign(Gtk.Align.START)
        health_lbl.set_margin_bottom(4)
        body_2.pack_start(health_lbl, False, False, 0)

        self.health_bar = Gtk.ProgressBar()
        self.health_bar.set_fraction(1.0)
        self.health_bar.set_margin_bottom(14)
        body_2.pack_start(self.health_bar, False, False, 0)

        # Battery History Graph
        history_label = Gtk.Label(label="BATTERY HISTORY")
        history_label.set_name("history-label")
        history_label.set_halign(Gtk.Align.START)
        history_label.set_margin_bottom(4)
        body_2.pack_start(history_label, False, False, 0)

        history_frame = Gtk.Frame()
        history_frame.set_name("history-graph")
        history_frame.set_shadow_type(Gtk.ShadowType.NONE)
        self.history_graph = BatteryHistoryGraph()
        history_frame.add(self.history_graph)
        history_frame.set_margin_bottom(14)
        body_2.pack_start(history_frame, False, False, 0)

        # Close button
        # btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        # btn_close = Gtk.Button(label="  CLOSE")
        # btn_close.set_name("btn-close")
        # btn_close.connect("clicked", lambda *a: self.hide())
        # btn_row.pack_end(btn_close, False, False, 0)
        # body.pack_start(btn_row, False, False, 0)

    def refresh(self, info):
        pct = info["capacity"]
        status = info["status"]

        self.arc.update(pct, status)
        self.pct_label.set_text(str(pct))
        self.time_label.set_text(datetime.now().strftime("%H:%M  ·  %a, %d %b %Y"))

        # Badge
        self.status_badge.set_text(status.upper())
        ctx = self.status_badge.get_style_context()
        for c in ["badge-charging", "badge-discharging", "badge-full", "badge-unknown"]:
            ctx.remove_class(c)
        badge_map = {
            "Charging": "badge-charging",
            "Discharging": "badge-discharging",
            "Full": "badge-full",
        }
        ctx.add_class(badge_map.get(status, "badge-unknown"))

        # Time remaining
        if info["time_remaining"]:
            prefix = "Full in " if status == "Charging" else "Left: "
            self.time_rem_label.set_text(prefix + info["time_remaining"])
        else:
            self.time_rem_label.set_text("")

        # Stats
        self._stats["power"].set_text(
            f"{info['power_w']} W" if info["power_w"] else "—"
        )
        self._stats["health"].set_text(
            f"{info['health_pct']}%" if info["health_pct"] else "—"
        )
        self._stats["energy"].set_text(
            f"{info['energy_now_wh']} / {info['energy_full_wh']} Wh"
            if info["energy_full_wh"]
            else "—"
        )
        self._stats["cycles"].set_text(info["cycle_count"] or "—")
        self._stats["temp"].set_text(
            f"{info['temperature']} °C" if info["temperature"] else "—"
        )
        self._stats["tech"].set_text(info["technology"] or "—")

        # Health bar
        if info["health_pct"]:
            self.health_bar.set_fraction(min(info["health_pct"] / 100, 1.0))
            self.health_bar.set_text(f"{info['health_pct']}%")
        else:
            self.health_bar.set_fraction(1.0)

        # Update history graph
        if info.get("history"):
            self.history_graph.update(info["history"])

        self.show_all()

    def show_at(self, x=None, y=None):
        self.show_all()
        if x is not None and y is not None:
            win_w, win_h = self.get_size()
            screen = Gdk.Screen.get_default()
            sw = screen.get_width()
            sh = screen.get_height()
            nx = max(0, min(x - win_w // 2, sw - win_w - 10))
            ny = max(10, y - win_h - 10)
            self.move(nx, ny)

    def toggle(self, x=None, y=None):
        if self.get_visible():
            self.hide()
        else:
            self.show_at(x, y)


# ─────────────────────────────────────────────
#  Main Applet
# ─────────────────────────────────────────────


class BatteryApplet:
    POLL_INTERVAL = 30  # seconds

    def __init__(self):
        self.reader = BatteryReader()
        self.popup = BatteryPopup()
        self._theme_palette = self.popup._theme_palette
        self._notified_low = False
        self._notified_full = False
        self._last_status = None
        self._last_info = None

        if HAS_NOTIFY:
            Notify.init("Battery Monitor")

        self._setup_tray()
        self._poll()
        GLib.timeout_add_seconds(self.POLL_INTERVAL, self._poll)

    # ── Tray setup ──────────────────────────────

    def _setup_tray(self):
        # Force use StatusIcon for tooltip support
        if HAS_INDICATOR:
        # if False:  # Disable AppIndicator3 to enable tooltip
            self.indicator = AppIndicator3.Indicator.new(
                "battery-applet", "battery", AppIndicator3.IndicatorCategory.HARDWARE
            )
            self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
            self.indicator.set_label("...", "100%")
            self._build_indicator_menu()
        else:
            # Use StatusIcon as fallback (supports tooltip)
            self.status_icon = Gtk.StatusIcon()
            self.status_icon.set_tooltip_text("Battery Monitor")
            self.status_icon.set_has_tooltip(True)
            self.status_icon.connect("activate", self._icon_activate)
            self.status_icon.connect("popup-menu", self._icon_menu)
            # Tooltip will be updated in _update_ui via set_tooltip_text
            self.status_icon.set_visible(True)

    def _round_percentage(self, pct):
        """Round percentage to nearest 10 (0, 10, 20, ..., 100)."""
        return max(0, min(100, round(pct / 10) * 10))

    def _get_icon_name(self, pct, status):
        """Get system icon name based on battery percentage and status."""
        rounded_pct = self._round_percentage(pct)
        icon_base = f"battery-{rounded_pct:03d}"
        if status == "Charging":
            return f"{icon_base}-charging"
        return icon_base

    def _build_indicator_menu(self):
        menu = Gtk.Menu()

        self.menu_info = Gtk.MenuItem(label="Battery: loading...")
        self.menu_info.set_sensitive(False)
        menu.append(self.menu_info)
        menu.append(Gtk.SeparatorMenuItem())

        item_show = Gtk.MenuItem(label="  Show Details")
        item_show.connect("activate", lambda *a: self._show_popup())
        menu.append(item_show)

        item_refresh = Gtk.MenuItem(label="  Refresh")
        item_refresh.connect("activate", lambda *a: self._poll())
        menu.append(item_refresh)

        menu.append(Gtk.SeparatorMenuItem())

        item_quit = Gtk.MenuItem(label="  Quit")
        item_quit.connect("activate", Gtk.main_quit)
        menu.append(item_quit)

        menu.show_all()
        self.indicator.set_menu(menu)

    def _icon_activate(self, icon):
        self._show_popup()

    def _icon_menu(self, icon, button, t):
        menu = Gtk.Menu()
        i1 = Gtk.MenuItem(label="Details")
        i1.connect("activate", lambda *a: self._show_popup())
        menu.append(i1)
        i2 = Gtk.MenuItem(label="Refresh")
        i2.connect("activate", lambda *a: self._poll())
        menu.append(i2)
        menu.append(Gtk.SeparatorMenuItem())
        iq = Gtk.MenuItem(label="Quit")
        iq.connect("activate", Gtk.main_quit)
        menu.append(iq)
        menu.show_all()
        menu.popup(None, None, None, None, button, t)

    # ── Polling ─────────────────────────────────

    def _poll(self):
        info = self.reader.get_info()
        GLib.idle_add(self._update_ui, info)
        return True

    def _update_ui(self, info):
        pct = info["capacity"]
        status = info["status"]
        icon_sym = "+" if status == "Charging" else ""
        label = f"{pct}%{icon_sym}"
        self._last_info = info

        if HAS_INDICATOR:
            self.indicator.set_label(label, "100%+")
            # Update the AppIndicator icon using system icon theme
            try:
                icon_name = self._get_icon_name(pct, status)
                self.indicator.set_icon_full(icon_name, f"Battery {pct}%")
            except Exception:
                pass
            if hasattr(self, "menu_info"):
                suffix = (
                    f" · {info['time_remaining']}" if info["time_remaining"] else ""
                )
                self.menu_info.set_label(f"Battery: {pct}% · {status}{suffix}")
        else:
            # For StatusIcon, use system icons as well
            try:
                icon_name = self._get_icon_name(pct, status)
                self.status_icon.set_from_icon_name(icon_name)
            except Exception:
                pass
            tip = f"Battery: {pct}% · {status}"
            if info["time_remaining"]:
                tip += f"\n{info['time_remaining']}"
            self.status_icon.set_tooltip_text(tip)

        if self.popup.get_visible():
            self.popup.refresh(info)

        self._check_notifications(info)
        self._last_status = status
        return False

    def _check_notifications(self, info):
        if not HAS_NOTIFY:
            return
        pct = info["capacity"]
        status = info["status"]

        if pct <= 15 and status == "Discharging" and not self._notified_low:
            self._notify(
                "Low Battery", f"Battery at {pct}%. Plug in charger!", "battery-caution"
            )
            self._notified_low = True
        elif pct > 20:
            self._notified_low = False

        if pct >= 100 and status == "Full" and not self._notified_full:
            self._notify(
                "Fully Charged", "You can safely unplug now.", "battery-full-charged"
            )
            self._notified_full = True
        elif pct < 99:
            self._notified_full = False

        if self._last_status and self._last_status != status:
            if status == "Charging":
                self._notify("Charging", f"Battery: {pct}%", "battery-caution-charging")
            elif status == "Discharging":
                self._notify("Unplugged", f"Battery: {pct}%", "battery-good")

    def _notify(self, title, body, icon="battery"):
        try:
            n = Notify.Notification.new(title, body, icon)
            n.show()
        except Exception:
            pass

    def _show_popup(self):
        info = self.reader.get_info()
        self.popup.refresh(info)
        screen = Gdk.Screen.get_default()
        self.popup.show_at(screen.get_width() - 20, screen.get_height() - 15)



    def run(self):
        try:
            Gtk.main()
        except KeyboardInterrupt:
            Gtk.main_quit()


# ─────────────────────────────────────────────
#  Entry Point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("""
  ⚡ Battery Applet for Linux
  ─────────────────────────────────────────
  Reads live data from /sys/class/power_supply
  System tray icon shows charge % in real time
  Click tray icon or menu → Show Details
  ─────────────────────────────────────────
    """)
    app = BatteryApplet()
    app.run()
