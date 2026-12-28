import html
import re

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QSizePolicy, \
    QVBoxLayout, QWidget

from Backend.cycle import Cycle
from Backend.cyclehelper import TOOL_RADIUS
from Backend.Cycles.cycleToolChange import CycleToolChange
from Backend.expression import evaluate
import Backend.Cycles # registers all cycle classes
from Backend.i18n import tr
from Frontend.colors import Colors
from Frontend.CustomElements.cycleIcon import cycle_icon
from Frontend.CustomElements.userWidgets import ParameterCheckboxWidget, ParameterItemWidget, ParameterTextWidget, \
    ParameterToolWidget, UserComboBox

JOB_FILE = "_single_cycle.gcode"


def single_cycle_classes():
    # the cycles that machine something on their own: the menu "Add Cycle" without the patterns
    return [cls for cls in Cycle.__subclasses__() if not cls.pinned and not cls.other and not cls.pattern]


def plain(text):
    # a hint without the ** marks, for a tooltip
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text)


class SingleCyclePanel(QWidget):
    """
    One cycle programmed on the machine page without changing the program: its type, the tool and its parameters,
    the errors the machine would stop at. Run sends it as a job of its own, Add to Program puts it into the program
    """
    changed = Signal() # a parameter, the type or the tool changed: the preview is drawn again
    runRequested = Signal()
    addRequested = Signal()

    def __init__(self, library, material):
        super().__init__()
        self.library = library
        self.material = material # function: the material of the program, for the cutting data of the tool
        self.cycle = None
        box = QVBoxLayout(self)
        box.setContentsMargins(4, 4, 4, 4)
        box.setSpacing(4)
        self.type_input = UserComboBox()
        ratio = self.devicePixelRatioF()
        for cls in single_cycle_classes():
            self.type_input.addItem(cycle_icon(cls(), pixel_ratio=ratio), cls.name, cls)
        self.type_input.setToolTip(tr("The kind of cycle"))
        box.addWidget(self.type_input)
        self.tool_widget = None # ParameterToolWidget, rebuilt when the library changes
        self.tool_row = QVBoxLayout()
        self.tool_row.setContentsMargins(0, 0, 0, 0)
        box.addLayout(self.tool_row)
        self.param_list = QListWidget()
        self.param_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        box.addWidget(self.param_list, 1)
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(f"color: {Colors.error}; font-weight: bold;")
        box.addWidget(self.error_label)
        buttons = QHBoxLayout()
        buttons.setSpacing(2)
        self.run_button = QPushButton(tr("Run Cycle"))
        self.run_button.setToolTip(tr("Send this cycle to the machine and run it, with the tool chosen above"))
        self.add_button = QPushButton(tr("Add to Program"))
        self.add_button.setToolTip(tr("Put a copy of this cycle into the program, below the selected cycle"))
        for button in (self.run_button, self.add_button):
            button.setStyleSheet(f"QPushButton {{ background-color: {Colors.background_button}; }}"
                                 f"QPushButton:disabled {{ color: {Colors.text_disabled}; }}")
            buttons.addWidget(button)
        box.addLayout(buttons)
        self.widgets = {}
        self.type_input.currentIndexChanged.connect(self.type_changed)
        self.run_button.clicked.connect(self.runRequested)
        self.add_button.clicked.connect(self.addRequested)
        self.machine_tool = None # tool number active on the machine, the default of the tool input
        self.type_changed()

    ############################### Inputs

    def refresh_tools(self, machine_tool = None):
        # the tool input from the library, on the tool chosen before or else the one active on the machine
        current = self.tool_number()
        if machine_tool is not None:
            self.machine_tool = machine_tool
        if self.tool_widget is not None:
            self.tool_widget.deleteLater()
            self.tool_widget = None
        if not self.library.tools:
            return
        number = current if current is not None else self.machine_tool
        if self.library.get(number) is None:
            number = self.library.tools[0].number
        self.tool_widget = ParameterToolWidget(tr("Tool"), self.library, number)
        self.tool_widget.label.setToolTip(tr("The tool the cycle runs with. If the machine has another one, the job "
                                             "changes to this one first (M6 with its data)"))
        self.tool_widget.input.currentIndexChanged.connect(lambda index: self.inputs_changed())
        self.tool_row.addWidget(self.tool_widget)
        self.inputs_changed()

    def tool_number(self):
        return self.tool_widget.input.currentData() if self.tool_widget is not None else None

    def type_changed(self):
        cls = self.type_input.currentData()
        self.cycle = cls() if cls is not None else None
        self.build_params()
        self.inputs_changed()

    def build_params(self):
        self.param_list.clear()
        self.widgets = {}
        if self.cycle is None:
            return
        cycle = self.cycle
        for key, (label, value) in cycle.params.items():
            if key in cycle.tool_params:
                continue # the tool comes from the tool input above
            if key in cycle.text_params:
                widget = ParameterTextWidget(label, value)
                widget.input.textChanged.connect(lambda k=key, w=widget: self.parameter_changed(k, w.input.toPlainText()))
            elif key in cycle.bool_params:
                widget = ParameterCheckboxWidget(label)
                widget.input.setChecked(bool(value))
                widget.input.toggled.connect(lambda checked, k=key: self.parameter_changed(k, float(checked)))
            else:
                widget = ParameterItemWidget(label, value)
                widget.input.textChanged.connect(lambda text, k=key: self.parameter_changed(k, text))
            widget.label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            hint = plain(cycle.hint(key)) or label
            widget.label.setToolTip(hint)
            widget.input.setToolTip(hint)
            item = QListWidgetItem(self.param_list)
            item.setSizeHint(QSize(1, widget.sizeHint().height()))
            self.param_list.setItemWidget(item, widget)
            self.widgets[key] = widget
        self.type_input.setToolTip(plain(cycle.description))

    def parameter_changed(self, key, value):
        if not isinstance(self.cycle.params[key][1], str):
            value = evaluate(value) # also a calculation like 40/2
            if value is None:
                return # incomplete input, keep the last value
        self.cycle.update_parameter(key, value)
        self.inputs_changed()

    def inputs_changed(self):
        self.show_errors()
        self.changed.emit()

    ############################### For the machine page

    def tool(self):
        # the Tool of the library with the cutting data of the program's material, None if it can't give it
        number = self.tool_number()
        return self.library.resolve(number, self.material()) if number is not None else None

    def tool_radius(self):
        number = self.tool_number()
        geometry = self.library.geometry(number) if number is not None else None
        return geometry.values["diameter"] / 2 if geometry is not None else TOOL_RADIUS

    def errors(self):
        # what keeps the cycle from running: no tool, tool data missing, the checks of the cycle
        if self.cycle is None:
            return [tr("Choose a cycle.")]
        number = self.tool_number()
        if number is None:
            return [tr("There are no tools yet, define one with Prepare.")]
        problems = []
        if number != self.machine_tool:
            problem = self.library.problem(number, self.material())
            if problem:
                problems.append(problem)
        try:
            problems += [error.text for error in self.cycle.all_errors(self.tool())]
        except (KeyError, ValueError, TypeError):
            problems.append(tr("A parameter isn't a number."))
        return problems

    def show_errors(self):
        errors = self.errors()
        self.error_label.setText("<br>".join(html.escape(error) for error in errors))
        self.error_label.setVisible(bool(errors))

    def job_text(self):
        # the job: the tool change if the machine has another tool, the cycle, the end like a program
        tool = self.tool()
        lines = [f"; {JOB_FILE}: {self.cycle.name}"]
        if self.tool_number() != self.machine_tool:
            lines.append(CycleToolChange(f"M6 T{self.tool_number()}").program_gcode(tool))
        lines += [self.cycle.program_gcode(tool), "; End of Program", "Resting_Position"]
        return "\n".join(lines)

    def set_enabled(self, can_run):
        self.run_button.setEnabled(can_run and not self.errors())
        self.add_button.setEnabled(self.cycle is not None)
