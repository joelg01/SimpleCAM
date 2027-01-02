import html
import re
from datetime import datetime

from PySide6.QtCore import QDateTime, QLocale, QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListView, QListWidget, QListWidgetItem, QMenu, QPushButton, \
    QSizePolicy, QSplitter, QVBoxLayout, QWidget

from Backend.cycle import Cycle
from Backend.cyclehelper import TOOL_RADIUS
from Backend.Cycles.cycleToolChange import CycleToolChange
from Backend.expression import evaluate
import Backend.Cycles # registers all cycle classes
from Backend.i18n import tr
from Backend.profilePath import PathError
from Backend.program import Program
from Frontend import cycleHistory
from Frontend.colors import Colors, selected_item_style
from Frontend.CustomElements.cycleIcon import ICON_SIZE, cycle_icon
from Frontend.CustomElements.simulationBar import time_text
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import ParameterCheckboxWidget, ParameterItemWidget, ParameterTextWidget, \
    ParameterToolWidget, UserComboBox
from Frontend.cycleTimes import CycleTimes

JOB_FILE = "_single_cycle.gcode"


def single_cycle_classes():
    # the cycles that machine something on their own: the menu "Add Cycle" without the patterns
    return [cls for cls in Cycle.__subclasses__() if not cls.other and not cls.pattern]


def plain(text):
    # a hint without the ** marks, for a tooltip
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text)


def value_text(cycle, key):
    # "label: value" of a parameter, a text (e.g. a path) only with its label
    label, value = cycle.params[key]
    if isinstance(value, str):
        return label
    return f"{label}: {value:g}"


class CycleHistoryList(QListWidget):
    """The single cycles sent to the machine, newest first. A click loads one, a right-click can delete it"""
    chosen = Signal(dict) # an entry of cycleHistory

    def __init__(self):
        super().__init__()
        self.entries = [] # of the rows
        self.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumHeight(60)
        self.setStyleSheet(f"""
            QListWidget {{ outline: 0; }}
            QListWidget::item {{ padding: 2px 4px; }}
            QListWidget::item:hover {{ background-color: {Colors.background_light}; }}
            QListWidget::item:selected {{ {selected_item_style()} }}
        """)
        self.itemClicked.connect(lambda item: self.chosen.emit(self.entries[self.row(item)]))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_menu)
        self.fill()

    def fill(self):
        self.clear()
        self.entries = []
        cycles = []
        for entry in cycleHistory.saved_entries():
            cycle = Cycle.from_data(entry["cycle"])
            if type(cycle) in single_cycle_classes(): # else a cycle this version doesn't know
                self.entries.append(entry)
                cycles.append(cycle)
        for row, (entry, cycle) in enumerate(zip(self.entries, cycles)):
            older = next((other for other in cycles[row + 1:] if type(other) is type(cycle)), type(cycle)())
            title = f"{cycle.name}   T{entry['tool']}   {self.time_text(entry)}"
            item = QListWidgetItem(cycle_icon(cycle, pixel_ratio=self.devicePixelRatioF()),
                                   f"{title}\n{self.summary(cycle, older)}")
            item.setToolTip("\n".join([title] + [value_text(cycle, key) for key in cycle.params]))
            self.addItem(item)

    @staticmethod
    def time_text(entry):
        # only the time for today
        time = datetime.fromisoformat(entry["time"])
        shown = QDateTime.fromString(entry["time"], Qt.ISODate)
        if time.date() == datetime.now().date():
            return QLocale().toString(shown.time(), QLocale.ShortFormat)
        return QLocale().toString(shown, QLocale.ShortFormat)

    @staticmethod
    def summary(cycle, older):
        # what tells it apart: the values that differ from the one of its kind sent before it (for the first one
        # from the defaults), else all of them
        keys = [key for key in cycle.params if key not in older.params
                or cycle.params[key][1] != older.params[key][1]]
        return ", ".join(value_text(cycle, key) for key in keys or cycle.params)

    def show_menu(self, position):
        item = self.itemAt(position)
        if item is None:
            return
        entry = self.entries[self.row(item)]
        menu = QMenu(self)
        load = menu.addAction(tr("Load"))
        delete = menu.addAction(tr("Delete"))
        menu.addSeparator()
        clear = menu.addAction(tr("Clear History"))
        action = menu.exec(self.viewport().mapToGlobal(position))
        if action is load:
            self.chosen.emit(entry)
        elif action is delete:
            self.delete(entry)
        elif action is clear:
            cycleHistory.save_entries([])
            self.fill()

    def delete(self, entry):
        cycleHistory.save_entries([other for other in cycleHistory.saved_entries() if other != entry])
        self.fill()


class SingleCyclePanel(QWidget):
    """
    One cycle programmed on the machine page without changing the program: its type, the tool and its parameters,
    the errors the machine would stop at. Run sends it as a job of its own, Add to Program puts it into the program. Below it the history of the cycles sent, a click loads one to change and send it again
    """
    changed = Signal() # a parameter, the type or the tool changed: the preview is drawn again
    runRequested = Signal()
    addRequested = Signal()

    def __init__(self, library, material):
        super().__init__()
        self.library = library
        self.material = material # function: the material of the program, for the cutting data of the tool
        self.cycle = None
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(6)
        splitter.setStyleSheet("QSplitter::handle { background-color: transparent; }")
        page.addWidget(splitter)
        inputs = QWidget()
        splitter.addWidget(inputs)
        box = QVBoxLayout(inputs)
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
        # lay the rows out again when the list gets its size: they are built while the panel is hidden (its tab isn't
        # shown), then they would keep the default width and push the inputs out of view
        self.param_list.setResizeMode(QListView.Adjust)
        box.addWidget(self.param_list, 1)
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(f"color: {Colors.error}; font-weight: bold;")
        box.addWidget(self.error_label)
        # the time like in the cycle list of a program: of a program with only this cycle, calculated in a thread
        self.time_program = Program(JOB_FILE, load=False)
        self.times = CycleTimes(library)
        self.times.changed.connect(self.show_time)
        self.time_label = QLabel()
        self.time_label.setToolTip(tr("Calculated from the feeds at 100 % and the accelerations of the machine data, like in "
                                      "the simulation. Without the tool change and the way to the cycle and back"))
        box.addWidget(self.time_label)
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
        history = QWidget()
        history_box = QVBoxLayout(history)
        history_box.setContentsMargins(0, 0, 0, 0)
        history_box.setSpacing(0)
        history_label = UserBigLabel(tr("History"))
        history_label.setToolTip(tr("The single cycles sent to the machine, the newest first. A click loads one with "
                                    "its tool, to change it and run it again"))
        history_box.addWidget(history_label)
        self.history = CycleHistoryList()
        self.history.chosen.connect(self.load_entry)
        history_box.addWidget(self.history)
        splitter.addWidget(history)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([2000, 1000])
        self.widgets = {}
        self.type_input.currentIndexChanged.connect(self.type_changed)
        self.run_button.clicked.connect(self.runRequested)
        self.add_button.clicked.connect(self.addRequested)
        self.machine_tool = None # tool number active on the machine, the default of the tool input
        self.type_changed()

    ############################### Inputs

    def refresh_tools(self, machine_tool = None, number = None):
        # the tool input from the library, on number, else the tool chosen before, else the one active on the machine.
        # A chosen tool that was deleted from the library stays, as an error, instead of becoming another one
        current = number if number is not None else self.tool_number()
        if machine_tool is not None:
            self.machine_tool = machine_tool
        if self.tool_widget is not None:
            self.tool_widget.deleteLater()
            self.tool_widget = None
        if not self.library.tools:
            return
        number = current if current is not None else self.machine_tool
        if current is None and self.library.get(number) is None:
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
                widget = ParameterTextWidget(label, value, reverse=cycle.reversible)
                if cycle.reversible:
                    widget.reverse_button.clicked.connect(self.reverse_path)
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
        for other in self.cycle.derived_params(): # e.g. the end Z that follows Z
            if other != key and other in self.widgets:
                widget = self.widgets[other].input
                widget.blockSignals(True)
                widget.setText(str(self.cycle.params[other][1]))
                widget.blockSignals(False)
        self.inputs_changed()

    def reverse_path(self):
        try:
            self.cycle.reverse()
        except PathError:
            return # an error of the cycle, already shown
        self.build_params()
        self.inputs_changed()

    def inputs_changed(self):
        self.show_errors()
        self.update_time()
        self.changed.emit()

    ############################### History

    def load_entry(self, entry):
        # a cycle sent before into the inputs, a copy: the history keeps what was sent
        cycle = Cycle.from_data(entry["cycle"])
        self.type_input.blockSignals(True)
        self.type_input.setCurrentIndex(single_cycle_classes().index(type(cycle)))
        self.type_input.blockSignals(False)
        self.cycle = cycle
        self.build_params()
        self.refresh_tools(number=entry["tool"])
        self.inputs_changed()

    def history_entry(self):
        return cycleHistory.new_entry(self.cycle, self.tool_number())

    def remember(self, entry):
        cycleHistory.add_entry(entry)
        self.history.fill()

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

    def update_time(self):
        # calculates the time again after a change, until it is there the old one stays
        stock = self.time_program.program_array[0]
        stock.params["MATERIAL"][1] = self.material()
        number = self.tool_number()
        if self.cycle is not None and number is not None:
            self.time_program.program_array = [stock, CycleToolChange(f"M6 T{number}"), self.cycle]
            self.times.update(self.time_program)
        self.show_time()

    def show_time(self):
        seconds = None if self.cycle is None or self.errors() else self.cycle.run_time
        self.time_label.setText(tr("Estimated time: {time}").format(time="–" if seconds is None else time_text(seconds)))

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
