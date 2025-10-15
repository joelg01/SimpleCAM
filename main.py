import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from aboutPage import AboutPage
from fileManagerPage import FileManagerPage
from mainPage import MainPage

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SimpleCAM")
        self.resize(800, 600)

        # Create a stacked widget
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        # Create pages
        self.main_page = MainPage(self.switch_page)
        self.file_manager_page = FileManagerPage(self.switch_page)
        self.about_page = AboutPage(self.switch_page)

        # Add them to the stack
        self.stack.addWidget(self.main_page)     # index 0
        self.stack.addWidget(self.file_manager_page) # index 1
        self.stack.addWidget(self.about_page) # index 1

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
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    app.exec()
