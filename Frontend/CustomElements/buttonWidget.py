from PySide6.QtGui import QColor, QPalette, QFont
from PySide6.QtWidgets import QWidget, QLabel
from PySide6.QtCore import Qt

from Frontend.colors import Colors


class ButtonWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_button};")
