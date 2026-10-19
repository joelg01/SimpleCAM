from PySide6.QtWidgets import QPushButton, QSizePolicy

from Frontend.colors import Colors


class PushButton(QPushButton):
    def __init__(self, name):
        super().__init__(name)
        self.setStyleSheet(f"background-color: {Colors.background_button};")
        self.setObjectName(name)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)  # Make button grow

