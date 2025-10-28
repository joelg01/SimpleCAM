# settingsPage.py
from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel

from Frontend.CustomElements.pushButton import PushButton


class HelpPage(QWidget):
    def __init__(self, switch_page):
        super().__init__()

        back_button = PushButton("Back to Main Page")
        back_button.clicked.connect(lambda: switch_page(0))

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Help"))
        layout.addWidget(back_button)

        self.setLayout(layout)
