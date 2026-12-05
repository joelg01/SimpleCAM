import os

from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from Frontend.helpPage import HelpPage
from Frontend.colors import Colors
from Frontend.mainPage import MainPage
from Frontend.preparePage import PreparePage
from Frontend.stockMaterialPage import StockMaterialPage
from Backend.toolLibrary import ToolLibrary


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SimpleCAM")
        self.setMinimumSize(1000, 850)
        self.setStyleSheet(f"background-color: {Colors.background_page};")

        # Create a stacked widget
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        # Create pages
        self.library = ToolLibrary() # one tool library for all pages
        self.main_page = MainPage(self.switch_page, self.library)
        self.prepare_page = PreparePage(self.switch_page, self.library) # tools, DXF import
        self.stock_material_page = StockMaterialPage(self.switch_page)
        self.about_page = HelpPage(self.switch_page)
        self.help_return = 0 # the page the help was opened from, its Return goes back there

        # Add them to the stack
        self.stack.addWidget(self.main_page)
        self.stack.addWidget(self.prepare_page)
        self.stack.addWidget(self.stock_material_page)
        self.stack.addWidget(self.about_page)

        # Start with main page
        self.stack.setCurrentWidget(self.main_page)
        self.main_page.show_program_name() # the window title, the page had no window while it loaded

    def closeEvent(self, event):
        # unsaved changes of the program: save, discard or keep the window open
        if self.main_page.confirm_discard():
            event.accept()
        else:
            event.ignore()

    def switch_page(self, index):
        if index == -1:
            index = self.help_return
        match index:
            case 0:
                # tools may have changed on the tools page, rebuild the tool selections
                index = self.main_page.handler.active_cycle_index
                self.main_page.load_all(index if index >= 0 else 9999)
                self.stack.setCurrentWidget(self.main_page)
            case 1:
                self.stack.setCurrentWidget(self.prepare_page)
            case 2:
                self.stack.setCurrentWidget(self.stock_material_page)
            case 10:
                self.open_help()

    def open_help(self):
        # the help shows the topic of what was on screen: the selected cycle, the tools or the DXF import
        current = self.stack.currentWidget()
        if current is self.about_page:
            return
        if current is self.main_page:
            self.help_return = 0
            handler = self.main_page.handler
            if 0 <= handler.active_cycle_index < len(handler.active_program.program_array):
                self.about_page.show_cycle_topic(type(handler.active_cycle))
        elif current is self.prepare_page:
            self.help_return = 1
            self.about_page.show_guide(("Tools", "Tools", "Tools", "DXF Import")[self.prepare_page.stack.currentIndex()])
        else:
            self.help_return = self.stack.indexOf(current)
        self.stack.setCurrentWidget(self.about_page)


if __name__ == "__main__":
    app = QApplication([])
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

    # ... load your windows or widgets
    window = MainWindow()
    window.show()
    app.exec()
