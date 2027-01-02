import os
import sys

from PySide6.QtCore import QLibraryInfo, QProcess, QTranslator
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QStackedWidget, QStyle, QVBoxLayout, QWidget

from Backend import i18n
from Backend.i18n import tr
from Frontend import appSettings

# the language and the color theme before the pages are imported: they translate and color while they are built
appSettings.apply_saved()

from Frontend.helpPage import HelpPage
from Frontend.colors import Colors, palette, rgb
from Frontend.CustomElements.bottomBar import BottomBar
from Frontend.machineModelPage import MachineModelPage
from Frontend.machinePage import MachinePage
from Frontend.mainPage import MainPage
from Frontend.preparePage import PreparePage
from Frontend.settingsPage import SettingsPage
from Backend.Cycles import CycleStock
from Backend.machineModel import MachineModel
from Backend.toolLibrary import ToolLibrary


class MainWindow(QMainWindow):
    MINIMUM_SIZE = (1024, 600) # px, fits a laptop screen at 150 % scaling
    START_SIZE = (1500, 900) # px, smaller screens start maximized

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SimpleCAM")
        self.setMinimumSize(*self.MINIMUM_SIZE)
        self.setStyleSheet(f"background-color: {Colors.background_page};")

        # the pages above the bottom bar, which shows the actions of the page and a button per page
        self.stack = QStackedWidget()
        self.bottom_bar = BottomBar()
        self.bottom_bar.pageRequested.connect(self.show_page)
        central = QWidget()
        layout = QVBoxLayout(central)
        margin = self.style().pixelMetric(QStyle.PM_LayoutLeftMargin) # in line with the boxes of the pages
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.stack)
        layout.addWidget(self.bottom_bar)
        self.bottom_bar.layout().setContentsMargins(margin, 4, margin, 6)
        self.setCentralWidget(central)

        # Create pages
        self.color_stock()
        self.machine_model = MachineModel()
        self.library = ToolLibrary(machine_model=self.machine_model) # one tool library for all pages
        self.main_page = MainPage(self.library, self.machine_model) # simulates the program on the machine model
        self.machine_page = MachinePage(self.main_page, self.library) # runs the program of the main page
        self.prepare_page = PreparePage(self.library) # tools, cutters, materials
        self.about_page = HelpPage()
        self.settings_page = SettingsPage(self.library) # language, color theme, defaults
        self.settings_page.restartRequested.connect(self.restart)
        self.settings_page.viewColorsChanged.connect(self.recolor)
        self.restarting = False # the unsaved changes were already asked for
        self.pages = {"Program": self.main_page, "Machine": self.machine_page, "Prepare": self.prepare_page,
                      "Settings": self.settings_page, "Help": self.about_page}
        for page in self.pages.values():
            self.stack.addWidget(page)
        # the editor of the machine model is seldom needed, it opens from the settings page and has no page button
        self.model_page = MachineModelPage(self.machine_model)
        self.stack.addWidget(self.model_page)
        self.settings_page.machineModelRequested.connect(self.show_model_page)
        self.model_page.back_button.clicked.connect(lambda: self.show_page("Settings"))

        # Start with main page
        self.show_page("Program")
        self.main_page.show_program_name() # the window title, the page had no window while it loaded

    @staticmethod
    def color_stock():
        # the stock paints itself in the 2D views and the cycle list like the cycles, in its own color
        CycleStock.color = tuple(round(255 * value) for value in rgb(Colors.stock_2d))

    def recolor(self):
        # other colors of the views chosen on the settings page
        self.color_stock()
        for view in (self.main_page.visualization, self.machine_page.visualization, self.model_page.view):
            view.recolor()

    def closeEvent(self, event):
        # unsaved changes of the program: save, discard or keep the window open
        if self.restarting or self.main_page.confirm_discard():
            event.accept()
        else:
            event.ignore()

    def show_page(self, name):
        if name == "Help":
            self.open_help() # before switching, it opens on the topic of the page shown
        elif name == "Program" and self.stack.currentWidget() is not self.main_page:
            # tools may have changed on the tools page, rebuild the tool selections; the selection of the machine page stays
            handler = self.main_page.handler
            index = handler.active_cycle_index
            self.main_page.load_all(index if index >= 0 else 9999, sorted(handler.selected_indices))
        page = self.pages[name]
        self.stack.setCurrentWidget(page)
        self.bottom_bar.show_page(name, page.actions)

    def show_model_page(self):
        self.stack.setCurrentWidget(self.model_page)
        self.bottom_bar.show_page("Settings", self.model_page.actions)

    def restart(self):
        # a new process with the saved language and theme, after the unsaved changes are saved or discarded
        if not self.main_page.confirm_discard():
            return
        if not QProcess.startDetached(sys.executable, sys.argv, os.getcwd())[0]:
            return
        self.restarting = True
        self.close()

    def open_help(self):
        # the help shows the topic of what was on screen: the selected cycle, or the guide of the page
        current = self.stack.currentWidget()
        if current is self.main_page:
            handler = self.main_page.handler
            if 0 <= handler.active_cycle_index < len(handler.active_program.program_array):
                self.about_page.show_cycle_topic(type(handler.active_cycle))
        elif current is self.machine_page:
            self.about_page.show_guide("Machine")
        elif current is self.settings_page:
            self.about_page.show_guide("Settings")
        elif current is self.model_page:
            self.about_page.show_guide("Machine Model")
        elif current is self.prepare_page:
            self.about_page.show_guide("Tools")

    def report_broken_library(self):
        # at the start: the tool database was damaged, the app runs with an empty one
        if self.library.broken_file is not None:
            QMessageBox.warning(self, tr("Tools"), tr("The tool database can't be read, so there are no tools, cutters and "
                                                      "materials now. The damaged file was kept as:\n{file}\n\nTo get "
                                                      "them back, close the app and put an older version of the file there "
                                                      "as {name}.").format(
                file=self.library.broken_file, name=os.path.basename(self.library.file_path)))

    def show_fitting(self):
        # the start size, maximized on a screen that is too small for it
        available = self.screen().availableGeometry()
        if available.width() < self.START_SIZE[0] or available.height() < self.START_SIZE[1]:
            self.showMaximized()
        else:
            self.resize(*self.START_SIZE)
            self.show()


def apply_style(app):
    # Global style settings, in the colors of the theme (Frontend/colors.py)
    app.setPalette(palette())
    app.setStyleSheet(f"""
        QWidget {{
            padding: 0px;
            margin: 0px;
            color: {Colors.text};
        }}
        QVBoxLayout {{
            border-radius: 0px;
            padding: 0px;
            margin: 0px;
        }}

        QHBoxLayout {{
            border-radius: 0px;
            padding: 30px;
            margin: 0px;
        }}

        QPushButton {{
            border: 1px solid {Colors.background_page};
            padding: 3px;
            border-radius: 0px;
            font-size: 14px;
            font-weight: bold;
        }}
        QPushButton:disabled {{
            color: {Colors.text_disabled};
        }}
        QLineEdit {{
            border: 1px solid {Colors.background_page};
            border-radius: 0px;
            font-weight: bold;
        }}

        QLabel {{
            border: 0px solid {Colors.background_page};
            padding: 2px;
            border-radius: 0px;
            font-weight: bold;
            margin: 2px;

        }}

        QComboBox {{
            border: 1px solid {Colors.background_page};
            border-radius: 0px;
            padding: 0px;
            margin: 0px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {Colors.background_light};
            selection-background-color: {Colors.selection};
            selection-color: {Colors.text_selected};
        }}

        QMenu {{
            background-color: {Colors.accent};     /* menu background */
            color: {Colors.menu_text};         /* text color */
            border: 1px solid #555;
            padding: 2px;
        }}
        QMenu::item {{
        background-color: {Colors.background_button};
        }}
        QMenu::item:disabled {{
            color: {Colors.text_disabled};
        }}
        QToolTip {{
            background-color: {Colors.background_light};
            color: {Colors.text};
            border: 1px solid {Colors.background_page};
        }}
        QCheckBox {{
            color: {Colors.background_button};
        }}
        QCheckBox::indicator, QListView::indicator {{
            width: 14px;
            height: 14px;
            border: 2px solid {Colors.accent};
            border-radius: 5px;
        }}
        QCheckBox::indicator:unchecked, QListView::indicator:unchecked {{
            background-color: {Colors.background_light};
        }}
        QCheckBox::indicator:checked, QListView::indicator:checked {{
            background-color: {Colors.accent};
            image: url("CHECK_ICON"); /* the styled indicator replaces the tick Qt draws */
        }}
    """.replace("CHECK_ICON", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                          "Frontend", "icons", "check.svg").replace("\\", "/")))


def install_qt_translation(app):
    # Qt's own texts (the buttons of message boxes, file dialogs) in the language of the app
    language = i18n.language()
    if language == i18n.DEFAULT:
        return
    translator = QTranslator(app)
    if translator.load(f"qtbase_{language}", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)


if __name__ == "__main__":
    app = QApplication([])
    install_qt_translation(app)
    apply_style(app)
    # the programs of the user, not in the repository: the file dialogs start there
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Gcodes"), exist_ok=True)

    # ... load your windows or widgets
    window = MainWindow()
    window.show_fitting()
    window.report_broken_library()
    app.exec()
