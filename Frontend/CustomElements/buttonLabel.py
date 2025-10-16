from PySide6.QtGui import QColor, QPalette, QFont
from PySide6.QtWidgets import QWidget, QLabel, QSizePolicy
from PySide6.QtCore import Qt

from Frontend.colors import Colors


class ButtonLabel(QLabel):
    def __init__(self, name):
        super().__init__(name)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)  # Make button grow
        self.setAlignment(Qt.AlignCenter)
        self.setObjectName(name)
        # --- Set a larger, bold font ---
        font = QFont()
        font.setPointSize(10)
        font.setBold(True)
        self.setFont(font)