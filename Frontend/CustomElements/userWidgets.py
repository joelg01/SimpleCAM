from PySide6.QtWidgets import QWidget, QLineEdit, QHBoxLayout

from Frontend.CustomElements.userLabels import UserSmallLabel
from Frontend.colors import Colors


class UserInteractWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_button};")
        self.setAutoFillBackground(True)



class UserNoInteractWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_button};")
        self.setAutoFillBackground(True)


class UserLineEdit(QLineEdit):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_button};")
        self.setAutoFillBackground(True)


class ParameterItemWidget(QWidget):
    def __init__(self, label_text, parent=None):
        super().__init__(parent)

        # Create label and text input
        self.label = UserSmallLabel(label_text)
        self.input = UserLineEdit()
        self.input.setFixedSize(60, 20)
        # Layout for the item
        layout = QHBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)
        #layout.setSpacing(0)
