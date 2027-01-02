from PySide6.QtGui import QColor, QPalette

# The color themes of the app, chosen on the settings page. The widgets read the colors when they are built, so the
# theme is set at the start (set_theme in main.py, before the pages are imported) and a change applies after a restart.
THEMES = {
    "blue": dict(
        background_page = "#0b68a5", # the window around the boxes
        background_medium = "#92ddeb", # bars: hint bar, the rows of boxes, bottom bar
        background_panel = "#74cee2", # boxes with lists and parameters
        background_button = "#62c7dd", # buttons and inputs
        background_light = "#a7e4e6", # hover, the shown subpage, text areas
        background_label = "#2399c4", # titles of boxes and parameters, the hint text
        selection = "#2399c4", # the selected row of a list, with text_selected
        accent = "#0b68a5", # the checked tab or page button, with text_selected; headings
        text = "#000000",
        text_selected = "#ffffff",
        menu_text = "#ffffff", # the entries of menus, on the button color
        text_disabled = "#6f8f99",
        text_off = "#5f7f8c", # a turned off cycle
        running = "#8fe0a6", # the cycle the machine runs, green like the tool in the views
        canvas = "#74cee2", # the 2D and 3D views and the tool picture
        sketch = "#a7e4e6", # the pictures of the hint bar
        grid = "#c8c8c8",
        axis = "#000000",
        error = "#e33d3d", # background of cycles the machine would refuse, error texts
        warning = "#f2a93b", # background of cycles that mill into an imported part, and of that text
        success = "#2e9e5b", # background of the hint bar after saving
        path_travel = "#ffffff", # the moves of the simulation: above the material,
        path_cut = "#0a2fb8", # cutting and
        path_plunge = "#c81e1e", # going down into the material
    ),
    "light": dict(
        background_page = "#c3cad2",
        background_medium = "#e3e7eb",
        background_panel = "#f4f6f8",
        background_button = "#dfe4ea",
        background_light = "#ffffff",
        background_label = "#d3dbe4",
        selection = "#3b7fc4",
        accent = "#2f6fb0",
        text = "#1b2128",
        text_selected = "#ffffff",
        menu_text = "#1b2128",
        text_disabled = "#8a949e",
        text_off = "#8a949e",
        running = "#9fe3b2",
        canvas = "#f4f6f8",
        sketch = "#ffffff",
        grid = "#dde2e7",
        axis = "#1b2128",
        error = "#e04848",
        warning = "#f5b94a",
        success = "#2e9e5b",
        path_travel = "#d08a00",
        path_cut = "#1f4fd0",
        path_plunge = "#d02828",
    ),
    "dark": dict(
        background_page = "#16191d",
        background_medium = "#22272d",
        background_panel = "#2b3138",
        background_button = "#39414a",
        background_light = "#47505b",
        background_label = "#334150",
        selection = "#2f6fb0",
        accent = "#3a7cc0",
        text = "#e2e6ea",
        text_selected = "#ffffff",
        menu_text = "#e2e6ea",
        text_disabled = "#76808a",
        text_off = "#7c8690",
        running = "#2e7048",
        canvas = "#6b7682", # mid gray: the black outlines and the colors of the cycles stay readable
        sketch = "#c9d0d7",
        grid = "#7a8591",
        axis = "#14171a",
        error = "#cf4444",
        warning = "#9a6414",
        success = "#2e8b57",
        path_travel = "#f0e6a0",
        path_cut = "#8fd8ff",
        path_plunge = "#ff8a7a",
    ),
}
DEFAULT_THEME = "blue"


class Colors:
    """The colors of the current theme as attributes, e.g. Colors.background_page."""
    theme = DEFAULT_THEME


def set_theme(name):
    if name not in THEMES:
        name = DEFAULT_THEME
    Colors.theme = name
    for role, color in THEMES[name].items():
        setattr(Colors, role, color)


def palette():
    # the Qt palette of the theme, for what the stylesheets don't color (default text, scroll bars, dialogs)
    result = QPalette()
    for role, color in ((QPalette.Window, Colors.background_panel), (QPalette.Base, Colors.background_light),
                        (QPalette.AlternateBase, Colors.background_panel), (QPalette.Button, Colors.background_button),
                        (QPalette.ToolTipBase, Colors.background_light), (QPalette.Highlight, Colors.selection),
                        (QPalette.WindowText, Colors.text), (QPalette.Text, Colors.text),
                        (QPalette.ButtonText, Colors.text), (QPalette.ToolTipText, Colors.text),
                        (QPalette.PlaceholderText, Colors.text_disabled), (QPalette.HighlightedText, Colors.text_selected),
                        (QPalette.BrightText, Colors.text_selected)):
        result.setColor(role, QColor(color))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        result.setColor(QPalette.Disabled, role, QColor(Colors.text_disabled))
    return result


def tab_style():
    # checkable buttons that work as tabs: the checked one in the accent color
    return (f"QPushButton {{ background-color: {Colors.background_button}; }}"
            f"QPushButton:checked {{ background-color: {Colors.accent}; color: {Colors.text_selected}; }}")


def selected_item_style():
    # the selected row of a list
    return f"background-color: {Colors.selection}; color: {Colors.text_selected};"


set_theme(DEFAULT_THEME)

# The axis colors of the handwheel (Handwheel/src/Screen.cpp axisColor): X red, Y green, Z blue. A B C take the colors of
# X Y Z, the handwheel's lighter ones can't be read on the light buttons
AXIS_COLORS = {"X": "#ff2828", "Y": "#28dc28", "Z": "#326eff"}
AXIS_COLORS.update(A=AXIS_COLORS["X"], B=AXIS_COLORS["Y"], C=AXIS_COLORS["Z"])
