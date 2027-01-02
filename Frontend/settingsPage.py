from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QButtonGroup, QColorDialog, QFrame, QGridLayout, QLabel, QPushButton, QScrollArea, \
    QVBoxLayout, QWidget

from Backend import i18n
from Backend.i18n import N_, tr
from Frontend import appSettings
from Frontend.colors import VIEW_COLORS, Colors, set_view_colors, tab_style
from Frontend.CustomElements.bottomBar import ActionBar
from Frontend.CustomElements.jogPanel import spindle_input
from Frontend.CustomElements.panelRow import panel_row
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.userLabels import UserBigLabel, UserSmallLabel
from Frontend.CustomElements.userWidgets import UserInteractWidget

THEME_NAMES = {"blue": N_("Blue"), "light": N_("Light"), "dark": N_("Dark")} # translated when shown
VIEW_NAMES = {"2d": "2D", "3d": "3D"}
# the colors of the views (VIEW_COLORS): name and what it is
VIEW_COLOR_NAMES = {
    "stock": (N_("Stock"), N_("The raw part, in 2D and 3D")),
    "floor": (N_("Deep Floors"), N_("The lowest milled floors in 3D, the heights between have colors between this and the stock")),
    "part": (N_("Imported Part"), N_("The finished part of a STEP import in 3D, drawn translucent")),
    "active": (N_("Selected Cycle"), N_("What the selected cycles mill in 3D. In 2D every cycle has its own color, the selected one is stronger")),
    "hover": (N_("Cycle under the Mouse"), N_("The cycle under the mouse in the cycle list or a 2D view")),
    "turned": (N_("Turned Cycles"), N_("Cycles milled with the rotary axes turned, in 2D")),
    "drawing": (N_("Import Lines"), N_("The lines of a DXF drawing and the edges of a STEP part")),
    "contour": (N_("Chosen Contours"), N_("The contours chosen in an import")),
    "tool": (N_("Tool"), N_("The tool in the simulation and on the Machine page")),
    "crash": (N_("Collision"), N_("The tool and the parts of the machine while they collide in the simulation")),
    "path_cut": (N_("Cutting Moves"), N_("The moves of the simulation that cut")),
    "path_plunge": (N_("Plunging Moves"), N_("The moves of the simulation that go down into the material")),
    "path_travel": (N_("Travel Moves"), N_("The moves of the simulation above the material")),
    "canvas": (N_("Background"), N_("The background of the views")),
    "grid": (N_("Grid"), N_("The grid of the views")),
    "axis": (N_("Zero Lines"), N_("The lines through the zero of the program")),
}


class SettingsPage(QWidget):
    """
    Language and color theme of the app, the colors of the views, how the views start and the default spindle speed of the machine page. A choice is saved right away; the pages translate
    and color their widgets while they are built, so language and theme apply after a restart (Restart Now). The
    view defaults apply when the views are built at the next start, they need no restart of their own.
    The colors of the views apply at once (MainWindow.recolor). The spindle speed applies when the machine page is shown again.
    """
    restartRequested = Signal()
    viewColorsChanged = Signal() # Colors has the new ones
    machineModelRequested = Signal() # opens the editor of the machine model

    def __init__(self, library):
        super().__init__()
        self.library = library # for the spindle range of the machine data
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        # what runs now: a choice that differs from it needs a restart
        self.active = (i18n.language(), Colors.theme)

        box = UserInteractWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(UserBigLabel(tr("Settings")))
        grid = QGridLayout()
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(10)
        self.language_group = self.choice_row(grid, 0, tr("Language"), i18n.LANGUAGES, self.active[0])
        self.theme_group = self.choice_row(grid, 1, tr("Color Theme"),
                                           {key: tr(name) for key, name in THEME_NAMES.items()}, self.active[1])
        heading = UserSmallLabel(tr("Visualization at the start"))
        heading.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        grid.addWidget(heading, 2, 0, 1, len(THEME_NAMES) + 1)
        self.view_group = self.choice_row(grid, 3, tr("View"), VIEW_NAMES, appSettings.saved_view())
        self.grid_group = self.choice_row(grid, 4, tr("3D Grid"), {True: tr("Shown"), False: tr("Hidden")},
                                          appSettings.saved_grid())
        heading = UserSmallLabel(tr("Machine page"))
        heading.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        grid.addWidget(heading, 5, 0, 1, len(THEME_NAMES) + 1)
        label = UserSmallLabel(tr("Spindle Speed"))
        label.setFixedWidth(160)
        label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        grid.addWidget(label, 6, 0)
        self.rpm = spindle_input()
        self.rpm.setToolTip(tr("The speed the spindle input of the Machine page starts with, e.g. for touching the "
                               "part. Its range comes from the machine data"))
        self.show_rpm()
        self.rpm.valueChanged.connect(appSettings.save_spindle_rpm)
        grid.addWidget(self.rpm, 6, 1)
        grid.setColumnStretch(len(THEME_NAMES) + 1, 1)
        layout.addLayout(grid)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setStyleSheet("font-weight: normal; padding: 4px 8px;")
        layout.addWidget(self.note)
        layout.addStretch()

        row, _ = panel_row([(box, None, 300), (self.colors_box(), 420, 320)])
        page_layout = QVBoxLayout(self)
        page_layout.addWidget(row)

        self.restart_button = PushButton(tr("Restart Now"))
        self.restart_button.clicked.connect(self.restartRequested)
        self.restart_button.setMinimumWidth(200)
        self.model_button = PushButton(tr("Edit Machine Model"))
        self.model_button.clicked.connect(self.machineModelRequested)
        self.model_button.setMinimumWidth(200)
        self.actions = ActionBar([self.restart_button, self.model_button])
        self.actions.row.addStretch(3) # two buttons, not across the whole bar
        self.update_note()

    def colors_box(self):
        # a button in its color per entry of VIEW_COLORS and one that brings back the default
        box = UserInteractWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(UserBigLabel(tr("Colors of the Views")))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        self.color_buttons, self.default_buttons = {}, {}
        for row, role in enumerate(VIEW_COLORS):
            name, hint = (tr(text) for text in VIEW_COLOR_NAMES[role])
            label = UserSmallLabel(name)
            label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            button = QPushButton()
            button.setFixedSize(80, 26)
            button.setAccessibleName(name)
            button.clicked.connect(lambda checked, r=role: self.choose_color(r))
            default = QPushButton(tr("Default"))
            default.setStyleSheet(f"background-color: {Colors.background_button};")
            default.setToolTip(tr("Back to the color the app has for this"))
            default.clicked.connect(lambda checked, r=role: self.set_color(r, None))
            for column, widget in enumerate((label, button, default)):
                grid.addWidget(widget, row, column)
                if widget is not default:
                    widget.setToolTip(hint)
            self.color_buttons[role], self.default_buttons[role] = button, default
        self.all_default = QPushButton(tr("All to Default"))
        self.all_default.setStyleSheet(f"background-color: {Colors.background_button};")
        self.all_default.clicked.connect(lambda: self.apply_colors({}))
        grid.addWidget(self.all_default, len(VIEW_COLORS), 1, 1, 2)
        grid.setRowStretch(len(VIEW_COLORS) + 1, 1)
        scroll.setWidget(inner)
        layout.addWidget(scroll)
        self.show_colors()
        return box

    def show_colors(self):
        for role, button in self.color_buttons.items():
            button.setStyleSheet(f"background-color: {getattr(Colors, role)};")
            self.default_buttons[role].setEnabled(role in Colors.chosen)
        self.all_default.setEnabled(bool(Colors.chosen))

    def choose_color(self, role):
        name = tr(VIEW_COLOR_NAMES[role][0])
        color = QColorDialog.getColor(QColor(getattr(Colors, role)), self, name)
        if color.isValid(): # not cancelled
            self.set_color(role, color.name())

    def set_color(self, role, color):
        # None: its default
        chosen = {key: value for key, value in Colors.chosen.items() if key != role}
        if color is not None:
            chosen[role] = color
        self.apply_colors(chosen)

    def apply_colors(self, chosen):
        set_view_colors(chosen)
        appSettings.save_view_colors(Colors.chosen)
        self.show_colors()
        self.viewColorsChanged.emit()

    def showEvent(self, event):
        # the machine data may have changed
        super().showEvent(event)
        self.show_rpm()

    def show_rpm(self):
        # only shows the saved speed (limited to the range), saves nothing
        with QSignalBlocker(self.rpm):
            self.rpm.setRange(*(round(value) for value in self.library.limits().spindle))
            self.rpm.setValue(appSettings.saved_spindle_rpm())

    def choice_row(self, grid, row, title, choices, current):
        # a label and one tab per choice (key: shown name), the current one checked
        label = UserSmallLabel(title)
        label.setFixedWidth(160)
        label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        grid.addWidget(label, row, 0)
        group = QButtonGroup(self)
        for column, (key, name) in enumerate(choices.items(), 1):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setMinimumWidth(110)
            button.setStyleSheet(tab_style())
            button.setChecked(key == current)
            button.setProperty("choice", key)
            group.addButton(button)
            grid.addWidget(button, row, column)
        group.buttonClicked.connect(self.choice_changed)
        return group

    def choice(self):
        # language and theme, the ones that need a restart
        return (self.language_group.checkedButton().property("choice"),
                self.theme_group.checkedButton().property("choice"))

    def view_choice(self):
        return (self.view_group.checkedButton().property("choice"),
                self.grid_group.checkedButton().property("choice"))

    def choice_changed(self, button = None):
        appSettings.save(*self.choice(), *self.view_choice())
        self.update_note()

    def update_note(self):
        # the language of the note is the one that runs, the new one isn't loaded yet
        pending = self.choice() != self.active
        self.restart_button.setEnabled(pending)
        self.note.setText(tr("Restart the app to apply the changes. Unsaved changes of the program can be saved first.")
                          if pending else tr("Changes are saved right away. Language and color theme apply after a restart of the app, "
                                            "the visualization settings the next time the app starts."))
