from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from Backend import i18n
from Backend.i18n import N_, tr
from Frontend import appSettings
from Frontend.colors import Colors, tab_style
from Frontend.CustomElements.bottomBar import ActionBar
from Frontend.CustomElements.jogPanel import spindle_input
from Frontend.CustomElements.panelRow import panel_row
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.userLabels import UserBigLabel, UserSmallLabel
from Frontend.CustomElements.userWidgets import UserInteractWidget

THEME_NAMES = {"blue": N_("Blue"), "light": N_("Light"), "dark": N_("Dark")} # translated when shown
VIEW_NAMES = {"2d": "2D", "3d": "3D"}


class SettingsPage(QWidget):
    """
    Language and color theme of the app, how the views start and the default spindle speed of the machine page. A choice is saved right away; the pages translate
    and color their widgets while they are built, so language and theme apply after a restart (Restart Now). The
    view defaults apply when the views are built at the next start, they need no restart of their own.
    The spindle speed applies when the machine page is shown again.
    """
    restartRequested = Signal()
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

        row, _ = panel_row([(box, None, 300)])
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
