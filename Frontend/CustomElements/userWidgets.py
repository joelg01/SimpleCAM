from PySide6.QtCore import QLocale, Signal
from PySide6.QtGui import QDoubleValidator
from PySide6.QtWidgets import QWidget, QLineEdit, QHBoxLayout, QCheckBox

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
    focused = Signal() # emitted when the input gets the keyboard focus, e.g. to show a hint

    def __init__(self, value):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_button};")
        self.setAutoFillBackground(True)
        self.setText(str(value))
        if isinstance(value, str):
            return # text parameter, e.g. custom G-code
        validator = QDoubleValidator(self)
        validator.setNotation(QDoubleValidator.StandardNotation)
        validator.setLocale(QLocale(QLocale.C))
        validator.setDecimals(3)          # limit decimal places
        validator.setRange(-9999.99, 9999.99)  # optional: restrict range
        self.setValidator(validator)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focused.emit()

    def value(self, default = 0.0):
        # number in the input, or default for incomplete input like "" or "-"
        try:
            return float(self.text())
        except ValueError:
            return default



class ParameterItemWidget(QWidget):
    def __init__(self, label_text, value, parent=None):
        super().__init__(parent)

        # Create label and text input
        self.label = UserSmallLabel(label_text)
        self.input = UserLineEdit(value)
        if isinstance(value, str):
            self.input.setFixedHeight(20) # text uses the full width
        else:
            self.input.setFixedSize(60, 20)
        # Layout for the item
        layout = QHBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)
        #layout.setSpacing(0)

class ParameterCheckboxWidget(QWidget):
    def __init__(self, label_text, parent=None):
        super().__init__(parent)

        # Create label and text input
        self.label = UserSmallLabel(label_text)
        self.input = QCheckBox()
        self.input.setFixedSize(60, 20)
        # Layout for the item
        layout = QHBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)
        #layout.setSpacing(0)
