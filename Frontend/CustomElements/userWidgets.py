from PySide6.QtCore import QRegularExpression, QSize, Signal
from PySide6.QtGui import QFontDatabase, QRegularExpressionValidator
from PySide6.QtWidgets import QWidget, QLineEdit, QHBoxLayout, QCheckBox, QComboBox, QPlainTextEdit, QPushButton, \
    QVBoxLayout

from Backend.expression import ALLOWED_CHARACTERS, evaluate, is_calculation
from Backend.i18n import tr
from Frontend.CustomElements.userLabels import UserSmallLabel
from Frontend.colors import Colors, tab_style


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
        # a number or a simple calculation (Backend/expression.py), worked out when the input is left or Enter pressed
        characters = QRegularExpression.escape(ALLOWED_CHARACTERS)
        self.setValidator(QRegularExpressionValidator(QRegularExpression(f"[{characters}]*"), self))
        self.setToolTip(tr("A number or a calculation, e.g. 40/2, -5-2 or 3*(2+1.5)"))
        self.integer = isinstance(value, int) # a count: results are shown without decimals
        self.last_value = float(value) # the value of the last complete input, it stays while one is unfinished
        self.textChanged.connect(self.remember_value)
        self.editingFinished.connect(self.show_result)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        # the shown value, it can have been set with blocked signals (e.g. by dragging a point in the view)
        self.remember_value(self.text())
        self.focused.emit()

    def value(self, default = 0.0):
        # number in the input (also the result of a calculation), or default for incomplete input like "" or "-"
        result = evaluate(self.text())
        return default if result is None else result

    def remember_value(self, text):
        result = evaluate(text)
        if result is not None:
            self.last_value = result

    def show_result(self):
        # a calculation becomes its result (the value was already taken while typing), an unfinished input like
        # "40/" or "" shows the value that is used instead of staying there
        if is_calculation(self.text()):
            self.setText(self.format(evaluate(self.text())))
        elif evaluate(self.text()) is None:
            self.setText(self.format(self.last_value))

    def format(self, value):
        if self.integer and value == round(value):
            return str(int(round(value)))
        return str(round(value, 4))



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
            self.input.addItem(library.label(tool), tool.number)
        if library.get(number) is None:
            # e.g. a loaded program with a deleted tool, show it instead of silently changing the program
            self.input.addItem(tr("T{number}: not in the tool library").format(number=number), number)
        self.input.setCurrentIndex(self.input.findData(number))
        layout = QHBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)


class ParameterMaterialWidget(ParameterErrorMixin, QWidget):
    """Parameter row with a material: the materials of the tool database, or none."""
    def __init__(self, label_text, library, name, parent=None):
        super().__init__(parent)
        self.label = UserSmallLabel(label_text)
        self.input = UserComboBox()
        self.input.setFixedHeight(20)
        self.input.addItem(tr("(none)"), "")
        for material in library.materials:
            self.input.addItem(material.name, material.name)
        if name and library.material(name) is None:
            # e.g. a program of a material that was renamed, show it instead of silently changing the program
            self.input.addItem(tr("{name}: not in the tool database").format(name=name), name)
        self.input.setCurrentIndex(self.input.findData(name))
        layout = QHBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)


class ParameterChoiceWidget(ParameterErrorMixin, QWidget):
    """Parameter row with a dropdown. choices: (shown text, value) each"""
    def __init__(self, label_text, choices, value, parent=None):
        super().__init__(parent)
        self.label = UserSmallLabel(label_text)
        self.input = UserComboBox()
        self.input.setFixedHeight(20)
        self.input.setMinimumContentsLength(8) # a long name doesn't widen the list
        self.input.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for text, data in choices:
            self.input.addItem(text, data)
        self.input.setCurrentIndex([data for _, data in choices].index(value))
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
    """
    Parameter with several lines of text, the label above a text box: code (e.g. the path of Mill Profile) in a fixed
    font without wrapping, else (a comment) wrapped in the normal font. button: text of a button beside the label that
    stays pressed, None without one. reverse: with a button "Reverse", for a path.
    """
    def __init__(self, label_text, value, parent=None, code=True, button=None, reverse=False):
        super().__init__(parent)
        self.label = UserSmallLabel(label_text)
        self.input = UserPlainTextEdit()
        self.input.setStyleSheet(f"background-color: {Colors.background_button};")
        if code:
            self.input.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
            self.input.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.input.setPlainText(str(value))
        self.input.setFixedHeight(120)
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addWidget(self.label, 1)
        self.button = None
        if button is not None:
            self.button = QPushButton(button)
            self.button.setCheckable(True)
            self.button.setStyleSheet(tab_style() + "QPushButton { padding: 2px 8px; }")
            header.addWidget(self.button)
        self.reverse_button = None
        if reverse:
            self.reverse_button = QPushButton(tr("Reverse"))
            self.reverse_button.setStyleSheet(tab_style() + "QPushButton { padding: 2px 8px; }")
            self.reverse_button.setToolTip(tr("The tool mills the same material in the other direction: turns the path around "
                                              "and switches Material on the Right"))
            if button is None:
                header.addWidget(self.reverse_button)
        layout.addLayout(header)
        if reverse and button is not None: # both don't fit beside the label
            header.removeWidget(self.button)
            buttons = QHBoxLayout()
            buttons.addWidget(self.button, 1)
            buttons.addWidget(self.reverse_button, 1)
            layout.addLayout(buttons)
        layout.addWidget(self.input)
        layout.setContentsMargins(0, 0, 0, 0)
