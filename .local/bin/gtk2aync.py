from pathlib import Path

from getGtkColor import ThemeConfig, Widgets, load_cache


# Tạo file rofi theme
def generate_rofi_theme(theme: ThemeConfig):
    # Extract colors from GTK widgets
    window = theme.widgets.get(Widgets.GtkWindow)
    button = theme.widgets.get(Widgets.GtkButton)
    label = theme.widgets.get(Widgets.GtkLabel)
    menu = theme.widgets.get(Widgets.GtkMenu)
    menuitem = theme.widgets.get(Widgets.GtkMenuItem)
    scrollbar = theme.widgets.get(Widgets.GtkScrollbar)

    # Extract special styles
    special = theme.special_styles
    
    # Base colors từ GtkWindow
    bg = window.background_color.NORMAL if window else "#1e1e2e"
    bg_alt = window.background_color.BACKDROP if window else "#313244"
    bg_selected = window.background_color.SELECTED if window else "#89b4fa"
    bg_active = window.background_color.ACTIVE if window else "#45475a"
    bg_hover = window.background_color.PRELIGHT if window else "#383848"

    fg = window.color.NORMAL if window else "#cdd6f4"
    fg_alt = window.color.INSENSITIVE if window else "#6c7086"
    fg_selected = window.color.SELECTED if window else "#ffffff"

    # Border colors
    border = button.border_color.NORMAL if button else "#585b70"
    border_active = button.border_color.ACTIVE if button else "#585b70"
    border_alt = button.border_color.PRELIGHT if button else "#45475a"

    # Button colors
    button_bg = button.background_color.NORMAL if button else "#313244"
    button_bg_hover = button.background_color.PRELIGHT if button else "#45475a"
    button_bg_active = button.background_color.ACTIVE if button else "#585b70"
    button_fg = button.color.NORMAL if button else "#cdd6f4"
    button_border = button.border_color.NORMAL if button else "#585b70"

    # Menu colors
    menu_bg = menu.background_color.NORMAL if menu else "#1e1e2e"
    menu_fg = menu.color.NORMAL if menu else "#cdd6f4"
    menu_border = menu.border_color.NORMAL if (menu and menu.border_color.NORMAL != "transparent") else border

    # MenuItem colors (for list items)
    item_bg = menuitem.background_color.NORMAL if menuitem else "transparent"
    item_bg_hover = menuitem.background_color.PRELIGHT if menuitem else "#45475a"
    item_bg_selected = menuitem.background_color.SELECTED if menuitem else "#89b4fa"
    item_fg = menuitem.color.NORMAL if menuitem else "#cdd6f4"
    item_fg_selected = menuitem.color.SELECTED if menuitem else "#1e1e2e"

    # Label colors (for text)
    text_normal = label.color.NORMAL if label else "#cdd6f4"
    text_link = label.color.LINK if label else "#89b4fa"
    text_dim = label.color.INSENSITIVE if label else "#6c7086"

    # Special Styles - Semantic colors from GTK theme
    # Error & Destructive (for urgent/dangerous actions)  
    error_bg = special.error.background_color.NORMAL if special.error else "#f38ba8"
    error_fg = special.error.color.NORMAL if special.error else "#ffffff"
    error_border = special.error.border_color.NORMAL if special.error else error_bg
    
    destructive_bg = special.destructiveaction.background_color.NORMAL if special.destructiveaction else error_bg
    destructive_fg = special.destructiveaction.color.NORMAL if special.destructiveaction else error_fg
    destructive_border = special.destructiveaction.border_color.NORMAL if special.destructiveaction else destructive_bg
    
    # Success & Suggested (for positive actions)
    success_bg = special.success.background_color.NORMAL if special.success else "#a6e3a1"
    success_fg = special.success.color.NORMAL if special.success else "#1e1e2e"
    success_border = special.success.border_color.NORMAL if special.success else success_bg
    
    suggested_bg = special.suggestedaction.background_color.NORMAL if special.suggestedaction else "#89b4fa"
    suggested_fg = special.suggestedaction.color.NORMAL if special.suggestedaction else "#1e1e2e"
    suggested_border = special.suggestedaction.border_color.NORMAL if special.suggestedaction else suggested_bg
    
    # Warning
    warning_bg = special.warning.background_color.NORMAL if special.warning else "#f9e2af"
    warning_fg = special.warning.color.NORMAL if special.warning else "#1e1e2e"
    warning_border = special.warning.border_color.NORMAL if special.warning else warning_bg
    
    # Accent
    accent_bg = special.accent.background_color.NORMAL if special.accent else bg_selected
    accent_fg = special.accent.color.NORMAL if special.accent else fg
    accent_border = special.accent.border_color.NORMAL if special.accent else accent_bg
    
    # Dim label (for secondary/muted text)
    dim_fg = special.dimlabel.color.NORMAL if special.dimlabel else fg_alt

    # Border radius từ GTK widgets
    window_radius = window.border_radius.NORMAL if window else 8
    button_radius = button.border_radius.NORMAL if button else 6
    menu_radius = menu.border_radius.NORMAL if menu else 8
    menuitem_radius = 5

    # Border width từ GTK widgets  
    window_border_width = 0
    button_border_width = 0
    menu_border_width = 0
    menuitem_border_width = 0

    rofi_theme = f"""* {{
    /* === Base Colors === */
    bg: {bg};
    bg-alt: {bg_alt};
    bg-selected: {bg_selected};
    bg-active: {bg_active};
    bg-hover: {bg_hover};

    fg: {fg};
    fg-alt: {fg_alt};
    fg-selected: {fg_selected};

    /* === Border Colors === */
    border: {border};
    border-active: {border_active};
    border-alt: {border_alt};

    /* === Button Colors === */
    button-bg: {button_bg};
    button-bg-hover: {button_bg_hover};
    button-bg-active: {button_bg_active};
    button-fg: {button_fg};
    button-border: {button_border};

    /* === Menu Colors === */
    menu-bg: {menu_bg};
    menu-fg: {menu_fg};
    menu-border: {menu_border};

    /* === List Item Colors === */
    item-bg: {item_bg};
    item-bg-hover: {item_bg_hover};
    item-bg-selected: {item_bg_selected};
    item-fg: {item_fg};
    item-fg-selected: {item_fg_selected};

    /* === Text Colors === */
    text-normal: {text_normal};
    text-link: {text_link};
    text-dim: {dim_fg};

    /* === Special Styles - Error & Destructive === */
    error: {error_bg};
    error-fg: {error_fg};
    error-border: {error_border};
    
    destructive: {destructive_bg};
    destructive-fg: {destructive_fg};
    destructive-border: {destructive_border};

    /* === Special Styles - Success & Suggested === */
    success: {success_bg};
    success-fg: {success_fg};
    success-border: {success_border};
    
    suggested: {suggested_bg};
    suggested-fg: {suggested_fg};
    suggested-border: {suggested_border};

    /* === Special Styles - Warning === */
    warning: {warning_bg};
    warning-fg: {warning_fg};
    warning-border: {warning_border};

    /* === Special Styles - Accent === */
    accent: {accent_bg};
    accent-fg: {accent_fg};
    accent-border: {accent_border};

    /* === Border Radius === */
    window-radius: {window_radius}px;
    button-radius: {button_radius}px;
    menu-radius: {menu_radius}px;
    item-radius: {menuitem_radius}px;

    /* === Border Width === */
    window-border-width: {window_border_width}px;
    button-border-width: {button_border_width}px;
    menu-border-width: {menu_border_width}px;
    item-border-width: {menuitem_border_width}px;

    /* === Legacy Support === */
    selected: {bg_selected};
    selected-fg: {item_fg_selected};
    urgent: {error_bg};

    
}}
"""

    rofi_path = Path.home() / ".config/rofi/gtk-sync.rasi"
    rofi_path.parent.mkdir(parents=True, exist_ok=True)

    with open(rofi_path, "w") as f:
        f.write(rofi_theme)

    return rofi_path

def hex_10_to_8(hex_color):
    if len(hex_color) == 9:  # Format: #RRGGBBAA
        r = hex_color[1:3]
        g = hex_color[3:5]
        b = hex_color[5:7]
        a = hex_color[7:9]
        return f"#{r}{g}{b}"
    return hex_color

def generate_polybar_theme(theme: ThemeConfig):
    # Extract colors from GTK widgets
    window = theme.widgets.get(Widgets.GtkWindow)
    button = theme.widgets.get(Widgets.GtkButton)
    label = theme.widgets.get(Widgets.GtkLabel)
    menuitem = theme.widgets.get(Widgets.GtkMenuItem)

    # Extract special styles
    special = theme.special_styles

    # Background and foreground
    background = window.background_color.NORMAL if window else "#1e1e2e"
    background_alt = window.background_color.BACKDROP if window else "#313244"
    foreground = window.color.NORMAL if window else "#cdd6f4"
    disabled = window.color.INSENSITIVE if window else "#6c7086"

    # Primary colors from special styles
    primary = window.background_color.SELECTED if window else "#89b4fa"
    suggested = special.suggestedaction.background_color.NORMAL if special.suggestedaction else primary
    
    # Semantic colors from special styles
    success = special.success.background_color.NORMAL if special.success else "#a6e3a1"
    error = special.error.background_color.NORMAL if special.error else "#f38ba8"
    warning = special.warning.background_color.NORMAL if special.warning else "#f9e2af"
    destructive = special.destructiveaction.background_color.NORMAL if special.destructiveaction else error
    
    # Legacy semantic colors (for backwards compatibility)
    green = success
    blue = primary
    red = error
    yellow = warning
    
    # Additional colors for better theming
    hover = menuitem.background_color.PRELIGHT if menuitem else "#45475a"
    active = window.background_color.ACTIVE if window else "#45475a"
    border = button.border_color.NORMAL if button else "#585b70"

    workspace_active_underline = menuitem.background_color.SELECTED if menuitem else "#89b4fa"

    template = (
        f"[colors]\n"
        f"; === Base Colors ===\n"
        f"background = {hex_10_to_8(background)}\n"
        f"background-alt = {hex_10_to_8(background_alt)}\n"
        f"foreground = {hex_10_to_8(foreground)}\n"
        f"disabled = {hex_10_to_8(disabled)}\n\n"
        f"; === Primary Colors ===\n"
        f"primary = {hex_10_to_8(primary)}\n"
        f"suggested = {hex_10_to_8(suggested)}\n\n"
        f"; === Special Styles - Semantic Colors ===\n"
        f"success = {hex_10_to_8(success)}\n"
        f"error = {hex_10_to_8(error)}\n"
        f"warning = {hex_10_to_8(warning)}\n"
        f"destructive = {hex_10_to_8(destructive)}\n\n"
        f"; === Legacy Semantic Colors ===\n"
        f"green = {hex_10_to_8(green)}\n"
        f"blue = {hex_10_to_8(blue)}\n"
        f"red = {hex_10_to_8(red)}\n"
        f"yellow = {hex_10_to_8(yellow)}\n"
        f"alert = {hex_10_to_8(error)}\n"
        f"accent = {hex_10_to_8(primary)}\n"
        f"secondary = {hex_10_to_8(success)}\n\n"
        f"; === Additional Colors ===\n"
        f"hover = {hex_10_to_8(hover)}\n"
        f"active = {hex_10_to_8(active)}\n"
        f"border = {hex_10_to_8(border)}\n"
        f"workspace_active_underline = {hex_10_to_8(workspace_active_underline)}\n"
    )

    polybar_path = Path.home() / ".config/polybar/colors.ini"
    polybar_path.parent.mkdir(parents=True, exist_ok=True)
    with open(polybar_path, "w") as f:
        f.write(template)
    return polybar_path


def generate_dunst_theme(theme: ThemeConfig):
    # Extract colors from GTK widgets
    window = theme.widgets.get(Widgets.GtkWindow)
    button = theme.widgets.get(Widgets.GtkButton)
    label = theme.widgets.get(Widgets.GtkLabel)
    menuitem = theme.widgets.get(Widgets.GtkMenuItem)

    # Extract special styles
    special = theme.special_styles

    # Normal/Low urgency colors
    bg_normal = window.background_color.BACKDROP if window else "#313244"
    fg_normal = window.color.NORMAL if window else "#cdd6f4"
    
    # Low urgency (subtle)
    bg_low = window.background_color.NORMAL if window else "#1e1e2e"
    fg_low = special.dimlabel.color.NORMAL if special.dimlabel else (label.color.INSENSITIVE if label else "#6c7086")
    
    # Critical colors from special styles
    bg_critical = special.destructiveaction.background_color.NORMAL if special.destructiveaction else "#f38ba8"
    fg_critical = special.destructiveaction.color.NORMAL if special.destructiveaction else "#ffffff"
    frame_critical = special.destructiveaction.border_color.NORMAL if special.destructiveaction else bg_critical

    # Progress colors
    progress_bg = window.background_color.NORMAL if window else "#1e1e2e"
    progress_fg = window.background_color.SELECTED if window else "#89b4fa"
    
    # Border and frame colors
    frame_color = button.border_color.NORMAL if button else "#585b70"
    separator_color = menuitem.border_color.NORMAL if menuitem else "#45475a"
    
    # Border properties từ GTK
    corner_radius = button.border_radius.NORMAL if button else 10
    frame_width = button.border_width.NORMAL.top if button else 2

    template = open(Path.home() / ".config/dunst/template.ini").read()

    # Replace color variables
    template = template.replace("${colors.bg_normal}", bg_normal)
    template = template.replace("${colors.fg_normal}", fg_normal)
    template = template.replace("${colors.bg_low}", bg_low)
    template = template.replace("${colors.fg_low}", fg_low)
    template = template.replace("${colors.bg_critical}", bg_critical)
    template = template.replace("${colors.fg_critical}", fg_critical)
    template = template.replace("${colors.frame_critical}", frame_critical)
    template = template.replace("${colors.progress_bg}", progress_bg)
    template = template.replace("${colors.progress_fg}", progress_fg)
    template = template.replace("${colors.frame_color}", frame_color)
    template = template.replace("${colors.separator_color}", separator_color)
    
    # Replace border properties
    template = template.replace("${border.corner_radius}", str(corner_radius))
    template = template.replace("${border.frame_width}", str(frame_width))

    dunst_path = Path.home() / ".config/dunst/dunstrc"
    dunst_path.parent.mkdir(parents=True, exist_ok=True)
    with open(dunst_path, "w") as f:
        f.write(template)
    return dunst_path


def print_colors(colors):
    print("Extracted colors:")
    for name, value in colors.items():
        print(f"  {name}: {value}")


def main():
    theme = load_cache()

    rofi_path = generate_rofi_theme(theme)
    polybar_path = generate_polybar_theme(theme)
    dunst_path = generate_dunst_theme(theme)

    print(f"Rofi theme generated at: {rofi_path}")
    print(f"Polybar theme generated at: {polybar_path}")
    print(f"Dunst theme generated at: {dunst_path}")


if __name__ == "__main__":
    main()
