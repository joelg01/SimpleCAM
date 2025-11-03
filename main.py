import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from Frontend.helpPage import HelpPage
from Frontend.colors import Colors
from Frontend.fileManagerPage import FileManagerPage
from Frontend.mainPage import MainPage

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SimpleCAM")
        self.setMinimumSize(800, 600)
        self.setStyleSheet(f"background-color: {Colors.background_page};")

        # Create a stacked widget
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        # Create pages
        self.main_page = MainPage(self.switch_page)
        self.file_manager_page = FileManagerPage(self.switch_page)
        self.about_page = HelpPage(self.switch_page)

        # Add them to the stack
        self.stack.addWidget(self.main_page)
        self.stack.addWidget(self.file_manager_page)
        self.stack.addWidget(self.about_page)

        # Start with main page
        self.stack.setCurrentWidget(self.main_page)

    def switch_page(self, index):
        match index:
            case 0:
                self.stack.setCurrentWidget(self.main_page)
            case 1:
                self.stack.setCurrentWidget(self.file_manager_page)
            case 10:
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
    """)

    # ... load your windows or widgets
    window = MainWindow()
    window.show()
    app.exec()
