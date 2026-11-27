from PySide6.QtCore import QLocale, QSize, Signal
from PySide6.QtGui import QDoubleValidator, QFontDatabase
from PySide6.QtWidgets import QWidget, QLineEdit, QHBoxLayout, QCheckBox, QComboBox, QPlainTextEdit, QVBoxLayout

from Frontend.CustomElements.userLabels import UserSmallLabel
from Frontend.colors import Colors


class UserInteractWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_panel};")
        self.setAutoFillBackground(True)



class UserNoInteractWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_panel};")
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



class ParameterErrorMixin:
    def set_error(self, error):
        # red input for the parameter that causes an error of the cycle
        color = Colors.error if error else Colors.background_button
        self.input.setStyleSheet(f"background-color: {color};")


class ParameterItemWidget(ParameterErrorMixin, QWidget):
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

class UserComboBox(QComboBox):
    focused = Signal() # emitted when the input gets the keyboard focus, e.g. to show a hint

    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_button};")

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focused.emit()


class ParameterToolWidget(ParameterErrorMixin, QWidget):
    """Parameter row with a tool number: only the tools of the tool library can be selected."""
    def __init__(self, label_text, library, number, parent=None):
        super().__init__(parent)
        self.label = UserSmallLabel(label_text)
        self.input = UserComboBox()
        self.input.setFixedHeight(20)
        for tool in library.tools:
            self.input.addItem(tool.label(), tool.number)
        if library.get(number) is None:
            # e.g. a loaded program with a deleted tool, show it instead of silently changing the program
            self.input.addItem(f"T{number}: not in the tool library", number)
        self.input.setCurrentIndex(self.input.findData(number))
        layout = QHBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)


class UserCheckBox(QCheckBox):
    focused = Signal() # emitted when the input gets the keyboard focus, e.g. to show a hint

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focused.emit()


class ParameterCheckboxWidget(QWidget):
    def __init__(self, label_text, parent=None):
        super().__init__(parent)

        # Create label and text input
        self.label = UserSmallLabel(label_text)
        self.input = UserCheckBox()
        self.input.setFixedSize(60, 20)
        # Layout for the item
        layout = QHBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)
        #layout.setSpacing(0)

    def set_error(self, error):
        pass # a checkbox is never the reason of an error


class UserPlainTextEdit(QPlainTextEdit):
    focused = Signal() # emitted when the input gets the keyboard focus, e.g. to show a hint

    def sizeHint(self):
        # narrow: the row takes the width of the parameter list instead of widening it (that would push the inputs
        # of the other parameters out of view), long lines scroll inside the box
        return QSize(100, super().sizeHint().height())

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focused.emit()


class ParameterTextWidget(ParameterErrorMixin, QWidget):
    """Parameter with several lines of text, e.g. the path of Mill Profile: the label above a text box."""
    def __init__(self, label_text, value, parent=None):
        super().__init__(parent)
        self.label = UserSmallLabel(label_text)
        self.input = UserPlainTextEdit()
        self.input.setStyleSheet(f"background-color: {Colors.background_button};")
        self.input.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.input.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.input.setPlainText(str(value))
        self.input.setFixedHeight(120)
        layout = QVBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)
