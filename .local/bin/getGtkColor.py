#!/usr/bin/env python3
from enum import Enum
from typing import Dict, Generic, Type, TypeVar

import gi
from pydantic import BaseModel, create_model

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
import json

from gi.repository import Gdk, GObject, Gtk


def rgba_to_hex(rgba):
    r = int(rgba.red * 255)
    g = int(rgba.green * 255)
    b = int(rgba.blue * 255)
    a = int(rgba.alpha * 255)
    return f"#{r:02x}{g:02x}{b:02x}{a:02x}"


def get_widget_colors(widget):
    ctx = widget.get_style_context()

    data = {
        "color": {},
        "background-color": {},
        "border-color": {},
        "outline-color": {},
        "border-radius": {},
        "border-width": {},
    }

    all_states = [Gtk.StateFlags.NORMAL] + list(Gtk.StateFlags)

    for state in all_states:
        ctx.set_state(state)

        try:
            fg = ctx.get_color(state)
            data["color"][state.name] = rgba_to_hex(fg)
        except Exception:
            print(
                f"Failed to get color for state {state.name} in widget {widget.__class__.__name__}"
            )

        for prop in ["background-color", "border-color", "outline-color", "border-radius", "border-width"]:
            try:
                value = ctx.get_property(prop, state)
                if isinstance(value, Gdk.RGBA):
                    data[prop][state.name] = rgba_to_hex(value)
                elif isinstance(value, (int, float)):
                    data[prop][state.name] = value
                elif isinstance(value, Gtk.Border):
                #     print(
                #         f"Property {prop} for state {state.name} in widget {widget.__class__.__name__} "
                #     )
                    data[prop][state.name] = {
                        "left": value.left,
                        "right": value.right,
                        "top": value.top,
                        "bottom": value.bottom,
                    }
                else:
                    print(
                        f"Property {prop} for state {state.name} in widget {widget.__class__.__name__} is not a color, got {type(value)}"
                    )
            except Exception as e:
                print(
                    f"Failed to get property {prop} for state {state.name} in widget {widget.__class__.__name__}: {e.__class__.__name__} - {e}"
                )

    return data


def create_widget_instance(gtype):
    try:
        if GObject.type_is_a(gtype, Gtk.Widget.__gtype__):
            return GObject.new(gtype)
    except Exception:
        return None
    return None


def get_styled_widget_colors(widget, style_classes):
    """Get colors for widget with specific style classes applied"""
    ctx = widget.get_style_context()
    
    # Add style classes
    for style_class in style_classes:
        ctx.add_class(style_class)
    
    colors = get_widget_colors(widget)
    
    # Remove style classes to restore original state
    for style_class in style_classes:
        ctx.remove_class(style_class)
    
    return colors


def list_widgets():
    result = {}

    # Offscreen → không hiển thị UI
    window = Gtk.OffscreenWindow()
    window.realize()
    window.hide()

    def walk(gtype):
        for child in GObject.type_children(gtype):
            name = GObject.type_name(child)

            widget = create_widget_instance(child)
            if widget:
                try:
                    window.add(widget)
                    widget.show()
                    window.realize()

                    result[name] = get_widget_colors(widget)

                    window.remove(widget)
                except Exception:
                    pass

            walk(child)

    walk(Gtk.Widget.__gtype__)
    return result


def get_special_widget_styles():
    """Get colors for common style classes like destructive-action, suggested-action, etc."""
    result = {}
    
    # Dùng cửa sổ thật nhưng giữ ẩn để lấy được màu chính xác
    window = Gtk.Window()
    window.set_default_size(1, 1)
    window.move(-1000, -1000)  # Di chuyển ra ngoài màn hình
    window.show()
    window.realize()
    
    # Style classes to extract
    style_classes = {
        "destructive-action": ["destructive-action"],
        "suggested-action": ["suggested-action"],
        "warning": ["warning"],
        "error": ["error"],
        "success": ["success"],
        "dim-label": ["dim-label"],
        "accent": ["accent"],
    }
    
    # Test with Button widget (most common use case)
    for style_name, classes in style_classes.items():
        button = Gtk.Button(label=style_name)
        try:
            # Add style classes trước khi add vào window
            ctx = button.get_style_context()
            for style_class in classes:
                ctx.add_class(style_class)
            
            window.add(button)
            button.show()
            
            # Force update style context
            while Gtk.events_pending():
                Gtk.main_iteration()
            
            result[style_name] = get_widget_colors(button)
            
            window.remove(button)
        except Exception as e:
            print(f"Failed to get style {style_name}: {e}")
    
    window.close()
    return result


def test_mode():
    """Mode test để hiển thị từng widget một cách từ từ"""
    import time
    
    window = Gtk.Window()
    window.set_title("GTK Widget Test Mode")
    window.set_default_size(400, 300)
    window.connect("destroy", Gtk.main_quit)
    
    vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    vbox.set_margin_top(10)
    vbox.set_margin_bottom(10)
    vbox.set_margin_start(10)
    vbox.set_margin_end(10)
    window.add(vbox)
    
    label = Gtk.Label()
    label.set_markup("<b>Đang tải widgets...</b>")
    vbox.pack_start(label, False, False, 0)
    
    widget_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
    scrolled = Gtk.ScrolledWindow()
    scrolled.add(widget_container)
    vbox.pack_start(scrolled, True, True, 0)
    
    window.show_all()
    
    def show_widgets():
        # Hiển thị special styles trước
        label.set_markup("<b>📦 Special Styles</b>")
        style_classes = {
            "destructive-action": ["destructive-action"],
            "suggested-action": ["suggested-action"],
            "warning": ["warning"],
            "error": ["error"],
            "success": ["success"],
            "dim-label": ["dim-label"],
            "accent": ["accent"],
        }
        
        for style_name, classes in style_classes.items():
            button = Gtk.Button(label=style_name)
            
            # Tạo một hàng hiển thị widget
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.set_margin_top(5)
            row.set_margin_bottom(5)
            
            # Label hiển thị tên style
            name_label = Gtk.Label()
            name_label.set_markup(f"<tt>🎨 {style_name}</tt>")
            name_label.set_xalign(0)
            name_label.set_size_request(200, -1)
            row.pack_start(name_label, False, False, 0)
            
            # Thêm style class
            ctx = button.get_style_context()
            for style_class in classes:
                ctx.add_class(style_class)
            
            button.set_size_request(150, -1)
            row.pack_start(button, False, False, 0)
            
            widget_container.pack_start(row, False, False, 0)
            row.show_all()
            
            # Update label
            label.set_markup(f"<b>🎨 Đang hiển thị style:</b> {style_name}")
            
            # Đợi một chút để người dùng nhìn thấy
            while Gtk.events_pending():
                Gtk.main_iteration()
            time.sleep(0.5)  # Delay 500ms cho special styles
        
        # Separator
        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        separator.set_margin_top(10)
        separator.set_margin_bottom(10)
        widget_container.pack_start(separator, False, False, 0)
        separator.show()
        
        # Hiển thị widgets thông thường
        label.set_markup("<b>📋 Standard Widgets</b>")
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.5)
        
        def walk(gtype, level=0):
            for child in GObject.type_children(gtype):
                name = GObject.type_name(child)
                
                widget = create_widget_instance(child)
                if widget:
                    try:
                        # Tạo một hàng hiển thị widget
                        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                        row.set_margin_top(5)
                        row.set_margin_bottom(5)
                        
                        # Label hiển thị tên widget
                        name_label = Gtk.Label()
                        name_label.set_markup(f"<tt>{name}</tt>")
                        name_label.set_xalign(0)
                        name_label.set_size_request(200, -1)
                        row.pack_start(name_label, False, False, 0)
                        
                        # Thêm widget thực tế (nếu có thể)
                        try:
                            if hasattr(widget, 'set_label'):
                                widget.set_label("Sample")
                            widget.set_size_request(150, -1)
                            row.pack_start(widget, False, False, 0)
                        except:
                            pass
                        
                        widget_container.pack_start(row, False, False, 0)
                        row.show_all()
                        
                        # Update label
                        label.set_markup(f"<b>📋 Đang hiển thị:</b> {name}")
                        
                        # Đợi một chút để người dùng nhìn thấy
                        while Gtk.events_pending():
                            Gtk.main_iteration()
                        time.sleep(0.3)  # Delay 300ms giữa các widget
                        
                    except Exception as e:
                        pass
                
                walk(child, level + 1)
        
        walk(Gtk.Widget.__gtype__)
        label.set_markup("<b>✅ Hoàn thành!</b> Đã hiển thị tất cả widgets.")
    
    # Chạy trong idle để không block UI
    from gi.repository import GLib
    GLib.idle_add(show_widgets)
    
    Gtk.main()


def main():
    import sys
    
    Gtk.init([])

    # Kiểm tra test mode
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        test_mode()
        return

    settings = Gtk.Settings.get_default()
    theme_name = settings.get_property("gtk-theme-name")

    data = {
        "theme": theme_name,
        "widgets": list_widgets(),
        "special_styles": get_special_widget_styles(),
    }

    json_ = json.dumps(data, indent=2)

    with open("gtk_colors.json", "w") as f:
        f.write(json_)


from enum import Enum
from typing import Dict

from pydantic import BaseModel, Field


class Widgets(str, Enum):
    GtkComboBox = "GtkComboBox"
    GtkMenuItem = "GtkMenuItem"
    GtkWindow = "GtkWindow"
    GtkDialog = "GtkDialog"
    GtkMessageDialog = "GtkMessageDialog"
    GtkColorSelectionDialog = "GtkColorSelectionDialog"
    GtkFileChooserDialog = "GtkFileChooserDialog"
    GtkFontSelectionDialog = "GtkFontSelectionDialog"
    GtkRecentChooserDialog = "GtkRecentChooserDialog"
    GtkOffscreenWindow = "GtkOffscreenWindow"
    GtkPlug = "GtkPlug"
    GtkToolItem = "GtkToolItem"
    GtkToolButton = "GtkToolButton"
    GtkButton = "GtkButton"
    GtkLinkButton = "GtkLinkButton"
    GtkToggleButton = "GtkToggleButton"
    GtkMenuButton = "GtkMenuButton"
    GtkScrolledWindow = "GtkScrolledWindow"
    GtkPlacesSidebar = "GtkPlacesSidebar"
    GtkViewport = "GtkViewport"
    GtkBox = "GtkBox"
    GtkButtonBox = "GtkButtonBox"
    GtkColorSelection = "GtkColorSelection"
    GtkShortcutsSection = "GtkShortcutsSection"
    GtkFileChooserWidget = "GtkFileChooserWidget"
    GtkPlacesView = "GtkPlacesView"
    GtkFontSelection = "GtkFontSelection"
    GtkRecentChooserWidget = "GtkRecentChooserWidget"
    GtkRecentChooserDefault = "GtkRecentChooserDefault"
    GtkIconView = "GtkIconView"
    GtkTreeView = "GtkTreeView"
    GtkTable = "GtkTable"
    GtkPaned = "GtkPaned"
    GtkMenu = "GtkMenu"
    GtkTreeMenu = "GtkTreeMenu"
    GtkNotebook = "GtkNotebook"
    GtkLabel = "GtkLabel"
    GtkAccelLabel = "GtkAccelLabel"
    GtkArrow = "GtkArrow"
    GtkImage = "GtkImage"
    GtkScrollbar = "GtkScrollbar"
    GtkHScrollbar = "GtkHScrollbar"
    GtkVScrollbar = "GtkVScrollbar"
    GtkScale = "GtkScale"

E = TypeVar("E")
class StatesValue(BaseModel, Generic[E]):
    NORMAL: E
    ACTIVE: E
    PRELIGHT: E
    SELECTED: E
    INSENSITIVE: E
    INCONSISTENT: E
    FOCUSED: E
    BACKDROP: E
    DIR_LTR: E
    DIR_RTL: E
    LINK: E
    VISITED: E
    CHECKED: E
    DROP_ACTIVE: E

class BorderSizes(BaseModel):
    left: int
    right: int
    top: int
    bottom: int

StateColors = StatesValue[str]


class WidgetStyle(BaseModel):
    color: StateColors
    background_color: StateColors = Field(alias="background-color")
    border_color: StateColors = Field(alias="border-color")
    outline_color: StateColors = Field(alias="outline-color")
    border_radius: StatesValue[int] = Field(alias="border-radius")
    border_width: StatesValue[BorderSizes] = Field(alias="border-width")

    model_config = {"populate_by_name": True}

class SpecialStyles(BaseModel):
    destructiveaction: WidgetStyle = Field(alias="destructive-action")
    suggestedaction: WidgetStyle = Field(alias="suggested-action")
    warning: WidgetStyle
    error: WidgetStyle
    success: WidgetStyle
    dimlabel: WidgetStyle = Field(alias="dim-label")
    accent: WidgetStyle

    model_config = {"populate_by_name": True}

class ThemeConfig(BaseModel):
    theme: str
    widgets: Dict[Widgets, WidgetStyle]
    special_styles: SpecialStyles


def load_cache():

    with open("gtk_colors.json", "r") as f:
        return ThemeConfig.parse_raw(f.read())


if __name__ == "__main__":
    main()
