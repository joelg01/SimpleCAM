from PySide6.QtGui import QColor, QPalette, QFont
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QSizePolicy
from PySide6.QtCore import Qt

from Frontend.colors import Colors


class PushButton(QPushButton):
    def __init__(self, name):
        super().__init__(name)
        self.setStyleSheet(f"background-color: {Colors.background_button};")
        self.setObjectName(name)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)  # Make button grow

        # --- Set a larger, bold font ---
        font = QFont()
        font.setPointSize(10)
        font.setBold(True)
        self.setFont(font)