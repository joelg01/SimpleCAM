# settingsPage.py
from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel

from Frontend.CustomElements.pushButton import PushButton


class FileManagerPage(QWidget):
    def __init__(self, switch_page):
        super().__init__()

        back_button = PushButton("Back to Main Page")
        back_button.clicked.connect(lambda: switch_page(0))

        layout = QVBoxLayout()
        layout.addWidget(QLabel("File Manager"))
        layout.addWidget(back_button)

        self.setLayout(layout)
