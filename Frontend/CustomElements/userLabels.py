from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QSizePolicy

from Frontend.colors import Colors


class UserBigLabel(QLabel):
    def __init__(self, name):
        super().__init__(name)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)  # Make button grow
        self.setAlignment(Qt.AlignCenter)
        self.setObjectName(name)
        self.setStyleSheet(f"background-color: {Colors.background_label};")
        self.setAutoFillBackground(True)

        # --- Set a larger, bold font ---
        font = QFont()
        font.setPointSize(10)
        font.setBold(True)
        self.setFont(font)

class UserSmallLabel(QLabel):
    def __init__(self, name):
        super().__init__(name)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)  # Make button grow
        self.setAlignment(Qt.AlignLeft)
        self.setObjectName(name)
        self.setStyleSheet(f"background-color: {Colors.background_label};")
        self.setAutoFillBackground(True)

