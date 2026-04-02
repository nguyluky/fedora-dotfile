#!/usr/bin/env python3
"""
GTK4 Icon Theme Browser
- Dropdown chọn theme
- Ô tìm kiếm lọc icon theo tên  (debounce 300 ms)
- Toggle nhóm theo chữ cái đầu  (rebuild chạy trên worker thread)
- Click vào icon → copy tên vào clipboard + toast
"""

import gi

gi.require_version("Gtk", "4.0")
import os
import threading
from collections import defaultdict

from gi.repository import Gdk, Gio, GLib, Gtk

ICON_SIZE = 48
CARD_WIDTH = 100
BATCH_SIZE = 100
SEARCH_DEBOUNCE_MS = 300  # ms sau lần gõ cuối mới thực sự lọc


# ─────────────────────────────────────────────────────────────────────────────
class IconCard(Gtk.Box):
    def __init__(self, name: str, paintable, on_click):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.set_size_request(CARD_WIDTH, CARD_WIDTH + 30)
        self.get_style_context().add_class("icon-card")
        self._icon_name = name

        img = Gtk.Image()
        img.set_pixel_size(ICON_SIZE)
        if paintable:
            img.set_from_paintable(paintable)
        else:
            img.set_from_icon_name("image-missing")

        lbl = Gtk.Label(label=name)
        lbl.set_max_width_chars(11)
        lbl.set_ellipsize(3)
        lbl.get_style_context().add_class("icon-name")

        self.append(img)
        self.append(lbl)
        self.set_tooltip_text(f"{name}\n(click để copy tên)")

        gesture = Gtk.GestureClick.new()
        gesture.connect("pressed", lambda g, n, x, y: on_click(name))
        self.add_controller(gesture)


# ─────────────────────────────────────────────────────────────────────────────
class BrowserWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Icon Theme Browser")
        self.set_default_size(1200, 760)

        self.current_theme = None
        self._pending_icons: list[str] = []
        self._all_icons: list[tuple] = []  # [(name, paintable)]
        self._icons_by_letter: dict = {}  # {'A': ['name1', ...]}
        self._paintables: dict = {}  # name -> paintable
        self._theme_obj = None
        self._total = self._loaded = 0
        self._toast_src = None
        self._grouped = False

        # Grouped-mode section refs: [(letter, section_widget)]
        self._group_sections: list = []

        # ── Concurrency guards ────────────────────────────────────────────────
        # Incremented every time we start a new scan/render → lets stale
        # background tasks detect they've been superseded.
        self._render_gen: int = 0

        # Debounce: GLib source-id for the pending search timer (or None)
        self._search_debounce_src = None

        # Lock protecting _all_icons / _paintables / _icons_by_letter while
        # the batch-render thread is still running
        self._icons_lock = threading.Lock()

        self._build_ui()
        self._inject_css()
        self._populate_themes()

    # ─────────────────────────────────────────────────── layout ──────────────
    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_child(root)

        # ── Toolbar ──────────────────────────────────────────────────────────
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        toolbar.set_margin_start(12)
        toolbar.set_margin_end(12)
        toolbar.set_margin_top(8)
        toolbar.set_margin_bottom(8)

        lbl_theme = Gtk.Label(label="<b>Theme:</b>")
        lbl_theme.set_use_markup(True)

        self.theme_combo = Gtk.DropDown()
        self.theme_combo.set_size_request(200, 36)
        self._theme_string_list = Gtk.StringList.new([])
        self.theme_combo.set_model(self._theme_string_list)
        self.theme_combo.connect("notify::selected", self._on_theme_changed)

        lbl_search = Gtk.Label(label="<b>Tìm kiếm:</b>")
        lbl_search.set_use_markup(True)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Nhập tên icon…")
        self.search_entry.set_size_request(260, 36)
        self.search_entry.connect("search-changed", self._on_search_changed)

        lbl_group = Gtk.Label(label="<b>Nhóm A-Z:</b>")
        lbl_group.set_use_markup(True)

        self.group_switch = Gtk.Switch()
        self.group_switch.set_valign(Gtk.Align.CENTER)
        self.group_switch.connect("notify::active", self._on_group_toggled)

        self.spinner = Gtk.Spinner()
        self.spinner.set_size_request(22, 22)

        self.status_label = Gtk.Label(label="Chọn một theme để bắt đầu…")
        self.status_label.set_halign(Gtk.Align.START)
        self.status_label.get_style_context().add_class("dim-label")

        for w in (
            lbl_theme,
            self.theme_combo,
            self._vsep(),
            lbl_search,
            self.search_entry,
            self._vsep(),
            lbl_group,
            self.group_switch,
            self._vsep(),
            self.spinner,
            self.status_label,
        ):
            toolbar.append(w)

        root.append(toolbar)
        root.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        # ── Overlay (scrolled content + toast) ───────────────────────────────
        self.overlay = Gtk.Overlay()
        self.overlay.set_vexpand(True)
        root.append(self.overlay)

        self.scrolled = Gtk.ScrolledWindow()
        self.scrolled.set_hexpand(True)
        self.scrolled.set_vexpand(True)
        self.scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.overlay.set_child(self.scrolled)

        self.content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.content_box.set_hexpand(True)
        self.scrolled.set_child(self.content_box)

        # Flat FlowBox — reused between loads
        self.flat_flowbox = self._make_flowbox(self._icon_filter_flat)

        # Toast
        self.toast_label = Gtk.Label(label="")
        self.toast_label.set_name("toast")
        self.toast_label.set_halign(Gtk.Align.CENTER)
        self.toast_label.set_valign(Gtk.Align.END)
        self.toast_label.set_margin_bottom(20)
        self.toast_label.set_visible(False)
        self.overlay.add_overlay(self.toast_label)
        self.overlay.set_measure_overlay(self.toast_label, False)

    def _vsep(self):
        s = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        s.set_margin_start(4)
        s.set_margin_end(4)
        return s

    def _make_flowbox(self, filter_func=None):
        fb = Gtk.FlowBox()
        fb.set_valign(Gtk.Align.START)
        fb.set_max_children_per_line(60)
        fb.set_min_children_per_line(4)
        fb.set_selection_mode(Gtk.SelectionMode.NONE)
        fb.set_homogeneous(True)
        fb.set_row_spacing(2)
        fb.set_column_spacing(2)
        if filter_func:
            fb.set_filter_func(filter_func)
        return fb

    # ─────────────────────────────────────────────────── CSS ─────────────────
    def _inject_css(self):
        css = b"""
        .icon-card { border-radius: 10px; padding: 6px 4px; }
        .icon-card:hover  { background-color: alpha(@accent_bg_color, 0.15); }
        .icon-card:active { background-color: alpha(@accent_bg_color, 0.38); }
        .icon-name {
            font-size: 0.72em;
            color: alpha(@window_fg_color, 0.55);
        }
        .letter-header {
            font-size: 1.3em; font-weight: bold;
            color: @accent_color;
            padding: 12px 16px 4px 16px;
        }
        .letter-divider { margin: 0 16px 4px 16px; }
        #toast {
            background-color: rgba(28,28,38,0.92);
            color: #ffffff;
            border-radius: 22px;
            padding: 8px 22px;
            font-weight: bold;
            font-size: 0.9em;
        }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    # ─────────────────────────────────────────────── theme discovery ──────────
    def _get_icon_dirs(self):
        return [
            d
            for d in [
                os.path.expanduser("~/.local/share/icons"),
                "/usr/share/icons",
                "/usr/local/share/icons",
            ]
            if os.path.isdir(d)
        ]

    def _find_themes(self):
        themes = set()
        for d in self._get_icon_dirs():
            try:
                for entry in os.scandir(d):
                    if entry.is_dir() and os.path.isfile(
                        os.path.join(entry.path, "index.theme")
                    ):
                        themes.add(entry.name)
            except PermissionError:
                pass
        return sorted(themes)

    def _populate_themes(self):
        themes = self._find_themes()
        self._all_themes = themes
        for t in themes:
            self._theme_string_list.append(t)
        settings = Gtk.Settings.get_default()
        current = settings.get_property("gtk-icon-theme-name")
        if current in themes:
            self.theme_combo.set_selected(themes.index(current))
        elif themes:
            self.theme_combo.set_selected(0)

    # ─────────────────────────────────────────────────── icon loading ─────────
    def _on_theme_changed(self, combo, _param):
        idx = combo.get_selected()
        if idx == Gtk.INVALID_LIST_POSITION:
            return
        theme_name = self._all_themes[idx]
        if theme_name == self.current_theme:
            return
        self.current_theme = theme_name
        self.search_entry.set_text("")
        self._load_icons(theme_name)

    def _load_icons(self, theme_name: str):
        # Cancel any ongoing work
        self._render_gen += 1
        self._cancel_search_debounce()

        with self._icons_lock:
            self._all_icons = []
            self._paintables = {}
            self._icons_by_letter = {}
        self._group_sections = []

        self.spinner.start()
        self.status_label.set_text(f'Đang quét icon của "{theme_name}"…')
        self._clear_content()

        gen = self._render_gen
        threading.Thread(
            target=self._scan_thread, args=(theme_name, gen), daemon=True
        ).start()

    def _scan_thread(self, theme_name: str, gen: int):
        """Worker: collect icon filenames (no GTK calls here)."""
        icon_names: set[str] = set()
        for base in self._get_icon_dirs():
            theme_dir = os.path.join(base, theme_name)
            if not os.path.isdir(theme_dir):
                continue
            for root_dir, _dirs, files in os.walk(theme_dir):
                for f in files:
                    name, ext = os.path.splitext(f)
                    if ext.lower() in (".png", ".svg", ".xpm"):
                        icon_names.add(name)
                # Bail early if superseded
                if gen != self._render_gen:
                    return

        if gen == self._render_gen:
            GLib.idle_add(self._start_render, theme_name, sorted(icon_names), gen)

    def _start_render(self, theme_name: str, icon_names: list, gen: int):
        if gen != self._render_gen:
            return GLib.SOURCE_REMOVE
        self._pending_icons = icon_names
        self._total = len(icon_names)
        self._loaded = 0

        self._theme_obj = Gtk.IconTheme.new()
        self._theme_obj.set_theme_name(theme_name)
        for d in self._get_icon_dirs():
            self._theme_obj.add_search_path(d)

        self._add_batch(gen)
        return GLib.SOURCE_REMOVE

    def _add_batch(self, gen: int):
        """Render one BATCH_SIZE chunk of icons on the main thread."""
        if gen != self._render_gen:
            return GLib.SOURCE_REMOVE

        batch = self._pending_icons[:BATCH_SIZE]
        self._pending_icons = self._pending_icons[BATCH_SIZE:]
        fallback = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())

        for name in batch:
            paintable = None
            for t in (self._theme_obj, fallback):
                try:
                    icon = t.lookup_icon(
                        name,
                        [],
                        ICON_SIZE,
                        1,
                        Gtk.TextDirection.NONE,
                        Gtk.IconLookupFlags(0),
                    )
                    if icon:
                        paintable = icon
                        break
                except Exception:
                    pass

            with self._icons_lock:
                self._all_icons.append((name, paintable))
                self._paintables[name] = paintable

            # Live append in flat mode
            if not self._grouped:
                card = IconCard(name, paintable, self._on_icon_clicked)
                self.flat_flowbox.append(card)

        self._loaded += len(batch)

        if self._pending_icons:
            self.status_label.set_text(
                f"Đang tải… {self._loaded:,} / {self._total:,} icon"
            )
            GLib.idle_add(self._add_batch, gen)
        else:
            # Build letter index on a worker thread so the main thread stays free
            threading.Thread(
                target=self._build_letter_index, args=(gen,), daemon=True
            ).start()

        return GLib.SOURCE_REMOVE

    def _build_letter_index(self, gen: int):
        """Worker: group icon names by first letter."""
        if gen != self._render_gen:
            return
        with self._icons_lock:
            snapshot = list(self._all_icons)

        by_letter: dict[str, list] = defaultdict(list)
        for name, _ in snapshot:
            letter = name[0].upper() if name else "#"
            if not letter.isalpha():
                letter = "#"
            by_letter[letter].append(name)

        if gen == self._render_gen:
            GLib.idle_add(self._on_letter_index_ready, dict(by_letter), gen)

    def _on_letter_index_ready(self, by_letter: dict, gen: int):
        if gen != self._render_gen:
            return GLib.SOURCE_REMOVE
        self._icons_by_letter = by_letter

        self.spinner.stop()
        self.status_label.set_text(
            f'✓  {self._total:,} icon — "{self.current_theme}"'
            "   ·   Click vào icon để copy tên"
        )
        if self._grouped:
            self._rebuild_view()
        return GLib.SOURCE_REMOVE

    # ─────────────────────────────────────────────── view rebuilding ──────────
    def _on_group_toggled(self, switch, _param):
        self._grouped = switch.get_active()
        if self._all_icons:
            self._rebuild_view()

    def _clear_content(self):
        child = self.content_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.content_box.remove(child)
            child = nxt

    def _rebuild_view(self):
        self._clear_content()
        self._group_sections = []

        if not self._grouped:
            self._build_flat_view()
        else:
            self._build_grouped_view()

    def _build_flat_view(self):
        child = self.flat_flowbox.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.flat_flowbox.remove(child)
            child = nxt

        self.flat_flowbox.set_margin_start(12)
        self.flat_flowbox.set_margin_end(12)
        self.flat_flowbox.set_margin_top(12)
        self.flat_flowbox.set_margin_bottom(12)

        with self._icons_lock:
            snapshot = list(self._all_icons)
        for name, paintable in snapshot:
            card = IconCard(name, paintable, self._on_icon_clicked)
            self.flat_flowbox.append(card)

        self.content_box.append(self.flat_flowbox)
        self.flat_flowbox.invalidate_filter()

    def _build_grouped_view(self):
        """Kick off background filtering, then populate UI when ready."""
        query = self.search_entry.get_text().lower().strip()
        gen = self._render_gen

        threading.Thread(
            target=self._filter_grouped_thread,
            args=(query, gen),
            daemon=True,
        ).start()

    def _filter_grouped_thread(self, query: str, gen: int):
        """Worker: compute {letter: [names]} respecting current query."""
        if gen != self._render_gen:
            return

        with self._icons_lock:
            snapshot = dict(self._icons_by_letter)

        result: dict[str, list] = {}
        for letter, names in snapshot.items():
            filtered = [n for n in names if query in n.lower()] if query else names
            if filtered:
                result[letter] = filtered

        if gen == self._render_gen:
            GLib.idle_add(self._apply_grouped_view, result, gen)

    def _apply_grouped_view(self, grouped: dict, gen: int):
        """Main thread: build section widgets from pre-filtered data."""
        if gen != self._render_gen:
            return GLib.SOURCE_REMOVE

        self._clear_content()
        self._group_sections = []

        for letter in sorted(grouped.keys(), key=lambda l: "~" if l == "#" else l):
            names = grouped[letter]

            section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

            header_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            header_row.set_margin_start(16)
            header_row.set_margin_top(10)
            header_row.set_margin_bottom(2)

            badge = Gtk.Label(label=f"  {letter}  ")
            badge.get_style_context().add_class("letter-header")

            count_lbl = Gtk.Label(
                label=f"<span size='small' alpha='60%'>{len(names)} icon</span>"
            )
            count_lbl.set_use_markup(True)
            count_lbl.set_valign(Gtk.Align.CENTER)

            sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            sep.set_hexpand(True)
            sep.set_valign(Gtk.Align.CENTER)
            sep.set_margin_end(16)
            sep.get_style_context().add_class("letter-divider")

            header_row.append(badge)
            header_row.append(count_lbl)
            header_row.append(sep)

            fb = self._make_flowbox()
            fb.set_margin_start(12)
            fb.set_margin_end(12)
            fb.set_margin_bottom(8)

            for name in names:
                paintable = self._paintables.get(name)
                card = IconCard(name, paintable, self._on_icon_clicked)
                fb.append(card)

            section.append(header_row)
            section.append(fb)
            self.content_box.append(section)
            self._group_sections.append((letter, section))

        return GLib.SOURCE_REMOVE

    # ─────────────────────────────────────────────── search + debounce ───────
    def _cancel_search_debounce(self):
        if self._search_debounce_src is not None:
            GLib.source_remove(self._search_debounce_src)
            self._search_debounce_src = None

    def _on_search_changed(self, _entry):
        """Called on every keystroke — schedule a debounced callback."""
        self._cancel_search_debounce()
        self._search_debounce_src = GLib.timeout_add(
            SEARCH_DEBOUNCE_MS, self._do_search
        )

    def _do_search(self):
        """Runs SEARCH_DEBOUNCE_MS after the last keystroke."""
        self._search_debounce_src = None  # timer fired, clear handle

        if not self._grouped:
            # Flat mode: GTK filter_func is fast — just invalidate
            self.flat_flowbox.invalidate_filter()
        else:
            # Grouped mode: rebuild sections off-thread
            if self._all_icons:
                self._build_grouped_view()

        return GLib.SOURCE_REMOVE  # don't repeat

    def _icon_filter_flat(self, child):
        query = self.search_entry.get_text().lower().strip()
        if not query:
            return True
        card = child.get_child()
        return query in getattr(card, "_icon_name", "").lower()

    # ─────────────────────────────────────────────── clipboard ───────────────
    def _on_icon_clicked(self, name: str):
        Gdk.Display.get_default().get_clipboard().set(name)
        self._show_toast(f"✓  Đã copy: {name}")

    # ─────────────────────────────────────────────── toast ───────────────────
    def _show_toast(self, msg: str):
        self.toast_label.set_label(msg)
        self.toast_label.set_visible(True)
        if self._toast_src:
            GLib.source_remove(self._toast_src)
        self._toast_src = GLib.timeout_add(2200, self._hide_toast)

    def _hide_toast(self):
        self.toast_label.set_visible(False)
        self._toast_src = None
        return False


# ─────────────────────────────────────────────────────────────────────────────
class App(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id="vn.claude.iconbrowser.gtk4",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )

    def do_activate(self):
        BrowserWindow(self).present()


if __name__ == "__main__":
    App().run()
