from PySide6.QtWidgets import QWidget


class Color(QWidget):
    def __init__(self, color):
        super().__init__()
        self.setMinimumSize(50, 50)

        self.setStyleSheet(f"background-color: {color};")
