import os

from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget, QStyle, QVBoxLayout, QWidget

from Frontend.helpPage import HelpPage
from Frontend.colors import Colors
from Frontend.CustomElements.bottomBar import BottomBar
from Frontend.machinePage import MachinePage
from Frontend.mainPage import MainPage
from Frontend.preparePage import PreparePage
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
        self.library = ToolLibrary() # one tool library for all pages
        self.main_page = MainPage(self.library)
        self.machine_page = MachinePage(self.main_page, self.library) # runs the program of the main page
        self.prepare_page = PreparePage(self.library) # tools, DXF import
        self.about_page = HelpPage()
        self.pages = {"Program": self.main_page, "Machine": self.machine_page, "Prepare": self.prepare_page,
                      "Help": self.about_page}
        for page in self.pages.values():
            self.stack.addWidget(page)

        # Start with main page
        self.show_page("Program")
        self.main_page.show_program_name() # the window title, the page had no window while it loaded

    def closeEvent(self, event):
        # unsaved changes of the program: save, discard or keep the window open
        if self.main_page.confirm_discard():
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

    def open_help(self):
        # the help shows the topic of what was on screen: the selected cycle, the tools or the DXF import
        current = self.stack.currentWidget()
        if current is self.main_page:
            handler = self.main_page.handler
            if 0 <= handler.active_cycle_index < len(handler.active_program.program_array):
                self.about_page.show_cycle_topic(type(handler.active_cycle))
        elif current is self.machine_page:
            self.about_page.show_guide("Machine")
        elif current is self.prepare_page:
            self.about_page.show_guide(("Tools", "Tools", "Tools", "DXF Import")[self.prepare_page.stack.currentIndex()])

    def show_fitting(self):
        # the start size, maximized on a screen that is too small for it
        available = self.screen().availableGeometry()
        if available.width() < self.START_SIZE[0] or available.height() < self.START_SIZE[1]:
            self.showMaximized()
        else:
            self.resize(*self.START_SIZE)
            self.show()


def apply_style(app):
    # Global style settings
    app.setStyleSheet("""
        QWidget {
            padding: 0px;
            margin: 0px;
        }
        QVBoxLayout {
            border-radius: 0px;
            padding: 0px;
            margin: 0px;
        }
        
        QHBoxLayout {
            border-radius: 0px;
            padding: 30px;
            margin: 0px;
        }

        QPushButton {
            border: 1px solid #0b68a5;
            padding: 3px;
            border-radius: 0px;
            font-size: 14px;
            font-weight: bold;
        }
        QLineEdit {
            border: 1px solid #0b68a5;
            border-radius: 0px;
            font-weight: bold;
        }
        
        QLabel {
            border: 0px solid #0b68a5;
            padding: 2px;
            border-radius: 0px;
            font-weight: bold;
            margin: 2px;

        }

        QComboBox {
            border: 1px solid #0b68a5;
            border-radius: 0px;
            padding: 0px;
            margin: 0px;
        }
        
        QMenu {
            background-color: #0b68a5;     /* menu background */
            color: white;                  /* text color */
            border: 1px solid #555;
            padding: 2px;
        }
        QMenu::item {
        background-color: #62c7dd;
        }
        QCheckBox {
            color: #62c7dd;
        }
        QCheckBox::indicator {
            width: 14px;
            height: 14px;
            border: 2px solid #0b68a5;
            border-radius: 5px;
        }
        QCheckBox::indicator:unchecked {
            background-color: #a7e4e6;
        }
        QCheckBox::indicator:checked {
            background-color: #0b68a5;
            image: url("CHECK_ICON"); /* the styled indicator replaces the tick Qt draws */
        }
    """.replace("CHECK_ICON", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                          "Frontend", "icons", "check.svg").replace("\\", "/")))


if __name__ == "__main__":
    app = QApplication([])
    apply_style(app)

    # ... load your windows or widgets
    window = MainWindow()
    window.show_fitting()
    app.exec()
