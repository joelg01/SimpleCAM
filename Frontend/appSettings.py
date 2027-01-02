import json

from Backend import i18n
from Frontend import colors
from Frontend.recentPrograms import settings

# the choices of the settings page, in the settings of the user (on Windows the registry) like the recent programs
LANGUAGE_KEY = "language"
THEME_KEY = "theme"
# how the views start: 2D or 3D, the 3D view with or without its grid
VIEW_KEY = "view"
GRID_KEY = "grid"
VIEWS = ("2d", "3d")
PERSPECTIVE_KEY = "perspective" # of the 3D views, as it was chosen last in one of them

MACHINE_KEY = "simulated_machine" # whether the simulation shows the machine model

PART_KEY = "part" # whether the 3D view shows the finished part of a STEP import for all cycles

MARGIN_KEY = "stock_margins" # of a stock around an imported part: at the sides, above and below
DEFAULT_MARGINS = (2.0, 1.0, 0.0) # mm

VIEW_COLORS_KEY = "view_colors" # the chosen colors of the views, {role: color} as JSON

SPINDLE_KEY = "spindle_rpm" # what the spindle speed of the machine page starts with


def saved_language():
    return settings().value(LANGUAGE_KEY, i18n.DEFAULT)


def saved_theme():
    return settings().value(THEME_KEY, colors.DEFAULT_THEME)


def saved_view_colors():
    try:
        chosen = json.loads(settings().value(VIEW_COLORS_KEY, "{}"))
    except (TypeError, ValueError):
        return {}
    return chosen if isinstance(chosen, dict) else {}


def save_view_colors(chosen):
    settings().setValue(VIEW_COLORS_KEY, json.dumps(chosen))


def saved_view():
    view = settings().value(VIEW_KEY, VIEWS[0])
    return view if view in VIEWS else VIEWS[0]


def saved_grid():
    return settings().value(GRID_KEY, True, type=bool)


def saved_perspective():
    return settings().value(PERSPECTIVE_KEY, True, type=bool)


def save_perspective(perspective):
    settings().setValue(PERSPECTIVE_KEY, perspective)


def saved_machine():
    return settings().value(MACHINE_KEY, True, type=bool)


def save_machine(shown):
    settings().setValue(MACHINE_KEY, shown)


def saved_part():
    return settings().value(PART_KEY, False, type=bool)


def save_part(shown):
    settings().setValue(PART_KEY, shown)


def saved_margins():
    try:
        margins = [float(value) for value in str(settings().value(MARGIN_KEY, "")).split(";")]
    except ValueError:
        margins = []
    return margins if len(margins) == 3 else list(DEFAULT_MARGINS)


def save_margins(margins):
    settings().setValue(MARGIN_KEY, ";".join(f"{value:g}" for value in margins))


def saved_spindle_rpm():
    # 0 until one was chosen: the slowest speed of the machine data
    return settings().value(SPINDLE_KEY, 0, type=int)


def save_spindle_rpm(rpm):
    settings().setValue(SPINDLE_KEY, rpm)


def save(language, theme, view, grid):
    settings().setValue(LANGUAGE_KEY, language)
    settings().setValue(THEME_KEY, theme)
    settings().setValue(VIEW_KEY, view)
    settings().setValue(GRID_KEY, grid)


def apply_saved():
    # once at the start, before the pages are imported: they translate and color while they are built
    i18n.set_language(saved_language())
    colors.set_theme(saved_theme())
    colors.set_view_colors(saved_view_colors())
