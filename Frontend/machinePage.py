import html
import os
from copy import deepcopy

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices
from PySide6.QtWidgets import QAbstractItemView, QApplication, QButtonGroup, QFrame, QStackedWidget, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, \
    QProgressBar, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget

from Backend import operationOrder
from Backend.cyclehelper import TOOL_RADIUS
from Backend.machinePosition import active_tool, tool_position, tool_radius as machine_tool_radius, \
    tool_value
from Frontend.appSettings import saved_spindle_rpm
from Frontend.colors import AXIS_COLORS, Colors, selected_item_style, tab_style
from Frontend.CustomElements.bottomBar import ActionBar
from Frontend.CustomElements.cycleIcon import ICON_SIZE, cycle_icon
from Frontend.CustomElements.indentDelegate import LEVEL, IndentDelegate, set_details
from Frontend.CustomElements.jogPanel import JogPanel
from Frontend.CustomElements.messagesPanel import MessagesPanel
from Frontend.CustomElements.panelRow import panel_row
from Frontend.CustomElements.singleCyclePanel import JOB_FILE as SINGLE_FILE, SingleCyclePanel
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget
from Frontend.CustomElements.visualizationPanel import VisualizationPanel
from Frontend.moonraker import MoonrakerClient, UPLOAD_FOLDER
from Frontend.recentPrograms import settings
from Frontend.toolChangePrompt import ToolChangePrompt
from Backend.i18n import N_, tr

ADDRESS_KEY = "machine_address" # in the settings of the user, like the recent programs
UPDATE_MS = 100 # the page shows the status at most this often, the machine sends it more often while moving
SELECTED_FILE = "_selected_cycles.gcode" # the jobs of single cycles, overwritten by the next one
FROM_FILE = "_from_cycle.gcode"
JOB_STATES = {"standby": tr("No job"), "printing": tr("Running"), "paused": tr("Paused"), "complete": tr("Finished"),
              "cancelled": tr("Cancelled"), "error": tr("Stopped by an error")}
RUNNING_MARK = "\u25b6 " # in front of its name


def axis_letter(axis):
    # the axis letter in its handwheel color (rich text)
    return f"<b style='color: {AXIS_COLORS[axis]};'>{axis}</b>"


class MachineCycleList(QListWidget):
    """The cycles of the program on the machine page: selectable (several with Ctrl and Shift), not editable"""
    def __init__(self):
        super().__init__()
        self.running = -1 # row of the cycle the machine runs, -1 for none
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.setItemDelegate(IndentDelegate(self)) # the cycles in a pattern are indented
        self.setStyleSheet(f"""
            QListWidget {{ outline: 0; }}
            QListWidget::item {{ padding: 4px; }}
            QListWidget::item:hover {{ background-color: {Colors.background_light}; }}
            QListWidget::item:selected {{ {selected_item_style()} }}
        """)

    def fill(self, program, active, selected):
        self.blockSignals(True)
        self.clear()
        self.running = -1
        for row, cycle in enumerate(program.program_array):
            self.addItem(program.label(row))
            item = self.item(row)
            item.setData(LEVEL, cycle.level)
            set_details(item, program, row)
            item.setIcon(cycle_icon(cycle, pixel_ratio=self.devicePixelRatioF()))
            if not cycle.enabled:
                font = item.font()
                font.setItalic(True)
                item.setFont(font)
                item.setForeground(QColor(Colors.text_off))
                item.setToolTip(tr("Turned off, the machine skips it"))
        if 0 <= active < self.count():
            self.setCurrentRow(active)
        for row in selected:
            if 0 <= row < self.count():
                self.item(row).setSelected(True)
        self.blockSignals(False)

    def update_details(self, program):
        # the second lines, after the times were calculated
        if self.count() == len(program.program_array):
            for row in range(self.count()):
                set_details(self.item(row), program, row)
            self.scheduleDelayedItemsLayout()

    def selected_rows(self):
        return sorted(self.row(item) for item in self.selectedItems())

    def set_running(self, row):
        # marks the cycle the machine runs (-1: none) and keeps it in sight
        if row == self.running:
            return
        for old, new in ((self.running, False), (row, True)):
            item = self.item(old) if 0 <= old < self.count() else None
            if item is None:
                continue
            text = item.text().removeprefix(RUNNING_MARK)
            item.setText(RUNNING_MARK + text if new else text)
            item.setBackground(QColor(Colors.running) if new else QBrush())
        self.running = row
        if 0 <= row < self.count():
            self.scrollToItem(self.item(row))


class MachinePage(QWidget):
    """
    Runs programs on the machine through Moonraker: sends the program, the selected cycles or the program from a
    cycle on, pauses, resumes and cancels it, and shows the state of the machine and the job. It shows the program of
    the program page, with the same selection
    """
    def __init__(self, main_page, library):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.main_page = main_page
        self.handler = main_page.handler # the program and the selection are shared with the program page
        self.library = library
        self.client = MoonrakerClient()
        self.tool_prompt = None # ToolChangePrompt, made when a job first waits for a tool
        self.job = None # (file below the gcodes folder, [(row, byte offset), ...]) of the job sent last
        self.program_starts = None # (file name, offsets) of the program file, for a job started elsewhere

        # status bar: connection, job, feed
        self.status_label = QLabel()
        self.status_label.setTextFormat(Qt.RichText)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(160)
        status_bar = QWidget()
        status_bar.setAttribute(Qt.WA_StyledBackground)
        status_bar.setStyleSheet(f"background-color: {Colors.background_label}; color: {Colors.text};")
        status_row = QHBoxLayout(status_bar)
        status_row.setContentsMargins(8, 4, 8, 4)
        status_row.addWidget(self.status_label, 1)
        status_row.addWidget(self.progress)

        # left: the program (its cycles to select what to send) or a single cycle, two tabs
        cycles_widget = UserInteractWidget()
        cycles_box = QVBoxLayout(cycles_widget)
        cycles_box.setContentsMargins(0, 0, 0, 0)
        cycles_box.setSpacing(0)
        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(0)
        self.program_tab = QPushButton(tr("Program"))
        self.single_tab = QPushButton(tr("Single Cycle"))
        tabs = QButtonGroup(self)
        for tab in (self.program_tab, self.single_tab):
            tab.setCheckable(True)
            tab.setStyleSheet(tab_style())
            tabs.addButton(tab)
            tabs_row.addWidget(tab)
        self.program_tab.setChecked(True)
        self.program_tab.setToolTip(tr("The cycles of the program, select the ones to send"))
        self.single_tab.setToolTip(tr("Program one cycle here and run it, without changing the program"))
        cycles_box.addLayout(tabs_row)
        self.left_stack = QStackedWidget()
        program_widget = QWidget()
        program_box = QVBoxLayout(program_widget)
        program_box.setContentsMargins(0, 0, 0, 0)
        program_box.setSpacing(0)
        self.program_label = UserBigLabel(tr("Program"))
        program_box.addWidget(self.program_label)
        self.cycles_list = MachineCycleList()
        program_box.addWidget(self.cycles_list)
        main_page.cycle_times.changed.connect(lambda: self.cycles_list.update_details(self.handler.active_program))
        self.left_stack.addWidget(program_widget)
        self.single = SingleCyclePanel(library, lambda: self.handler.active_program.material(self.handler.active_cycle_index))
        self.left_stack.addWidget(self.single)
        cycles_box.addWidget(self.left_stack)

        # the views above the messages of the machine
        self.visualization = VisualizationPanel(self.handler, library, editable=False,
                                                machine_model=self.handler.machine_model)
        self.messages = MessagesPanel(self.client)
        center = QSplitter(Qt.Vertical)
        center.setChildrenCollapsible(False)
        center.setHandleWidth(8)
        center.setStyleSheet("QSplitter::handle { background-color: transparent; }")
        center.addWidget(self.visualization)
        center.addWidget(self.messages)
        center.setStretchFactor(0, 3)
        center.setStretchFactor(1, 1)
        center.setSizes([3000, 1000])

        # the machine: where it is, jogging, its state. Scrolls if the window is too low for it
        machine_widget = UserNoInteractWidget()
        outer_box = QVBoxLayout(machine_widget)
        outer_box.setContentsMargins(0, 0, 0, 0)
        outer_box.setSpacing(0)
        outer_box.addWidget(UserBigLabel(tr("Machine")))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        machine_box = QVBoxLayout(inner)
        machine_box.setContentsMargins(0, 0, 0, 0)
        machine_box.setSpacing(0)
        scroll.setWidget(inner)
        outer_box.addWidget(scroll)
        address_row = QHBoxLayout()
        address_row.setContentsMargins(6, 4, 6, 0)
        self.address_input = QLineEdit(settings().value(ADDRESS_KEY, "") or "")
        self.address_input.setPlaceholderText(tr("IP address, e.g. 192.168.1.50"))
        self.address_input.setToolTip(tr("Address of the machine (Moonraker). Port 7125 unless given as address:port"))
        self.connect_button = QPushButton(tr("Connect"))
        self.connect_button.setStyleSheet(f"background-color: {Colors.background_button};")
        address_row.addWidget(self.address_input, 1)
        address_row.addWidget(self.connect_button)
        machine_box.addLayout(address_row)
        mainsail_row = QHBoxLayout()
        mainsail_row.setContentsMargins(6, 2, 6, 0)
        self.mainsail_button = QPushButton(tr("Open Mainsail"))
        self.mainsail_button.setStyleSheet(f"QPushButton {{ background-color: {Colors.background_button}; }}"
                                           f"QPushButton:disabled {{ color: {Colors.text_disabled}; }}")
        self.mainsail_button.setToolTip(tr("The web interface of the machine in the browser, e.g. for its console, "
                                           "config and webcam"))
        mainsail_row.addWidget(self.mainsail_button)
        machine_box.addLayout(mainsail_row)
        self.position_label = QLabel()
        self.position_label.setTextFormat(Qt.RichText)
        self.position_label.setStyleSheet("padding: 6px; font-weight: normal;")
        machine_box.addWidget(self.position_label)
        self.jog_panel = JogPanel(self.client)
        self.jog_panel.set_spindle(library.limits().spindle, saved_spindle_rpm())
        machine_box.addWidget(self.jog_panel)
        self.machine_label = QLabel()
        self.machine_label.setTextFormat(Qt.RichText)
        self.machine_label.setWordWrap(True)
        self.machine_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.machine_label.setStyleSheet("padding: 6px; font-weight: normal;")
        machine_box.addWidget(self.machine_label)
        machine_box.addStretch()

        middle_widget, _ = panel_row([(cycles_widget, 240, 200), (center, None, 300), (machine_widget, 290, 260)])

        layout = QVBoxLayout(self)
        layout.addWidget(status_bar)
        layout.addWidget(middle_widget)

        # actions in the bottom bar of the window
        self.send_program_button = PushButton(tr("Send Program"))
        self.send_all_button = PushButton(tr("Send All Operations"))
        self.send_selected_button = PushButton(tr("Send Selected"))
        self.start_from_button = PushButton(tr("Start from Selected"))
        self.pause_button = PushButton(tr("Pause"))
        self.resume_button = PushButton(tr("Resume"))
        self.cancel_button = PushButton(tr("Cancel"))
        self.actions = ActionBar([self.send_program_button, self.send_all_button, self.send_selected_button, self.start_from_button,
                                  self.pause_button, self.resume_button, self.cancel_button])
        for button in (self.send_program_button, self.send_all_button, self.send_selected_button, self.start_from_button):
            self.actions.row.setStretchFactor(button, 2) # the longer texts get more of the room
        for button, tip in ((self.send_program_button, N_("Upload the program to the machine and start it")),
                            (self.send_all_button, N_("Run all operations in one job, with all parts clamped at their datums. "
                                                      "They take turns, so that the tool is changed as rarely as possible")),
                            (self.send_selected_button, N_("Run only the selected cycles, with the tool and rotary "
                                                           "position they have in the program")),
                            (self.start_from_button, N_("Run the program from the first selected cycle to the end, "
                                                        "with the tool and rotary position it has there")),
                            (self.pause_button, N_("Pause the job, the machine stops after the current move")),
                            (self.resume_button, N_("Continue the paused job")),
                            (self.cancel_button, N_("Stop the job"))):
            button.setToolTip(tr(tip))

        self.send_program_button.clicked.connect(self.send_program)
        self.send_all_button.clicked.connect(self.send_all)
        self.send_selected_button.clicked.connect(self.send_selected)
        self.start_from_button.clicked.connect(self.start_from_selected)
        self.pause_button.clicked.connect(self.client.pause)
        self.resume_button.clicked.connect(lambda: self.client.resume())
        self.cancel_button.clicked.connect(self.cancel_clicked)
        self.connect_button.clicked.connect(self.connect_clicked)
        self.mainsail_button.clicked.connect(self.open_mainsail)
        self.address_input.returnPressed.connect(self.connect_clicked)
        self.single_tab.toggled.connect(self.show_single)
        self.single.changed.connect(self.show_preview)
        self.single.runRequested.connect(self.run_single)
        self.single.addRequested.connect(self.add_single)
        self.cycles_list.itemClicked.connect(self.cycle_clicked)
        self.cycles_list.itemSelectionChanged.connect(self.update_buttons)
        for view in self.visualization.views_2d():
            view.cycleClicked.connect(self.cycle_view_clicked)
        self.client.connectionChanged.connect(lambda connected: self.update_status())
        self.client.klippyStateChanged.connect(lambda state: self.update_status())
        self.client.statusChanged.connect(lambda status: self.update_timer.start())
        # the status comes in many small updates while the machine moves, the page shows them together
        self.update_timer = QTimer(self)
        self.update_timer.setSingleShot(True)
        self.update_timer.setInterval(UPDATE_MS)
        self.update_timer.timeout.connect(self.update_status)

        if self.address_input.text().strip():
            self.client.set_address(self.address_input.text())
        self.update_status()

    ############################### Program and selection

    def showEvent(self, event):
        # the program page may have changed the program or the selection, the prepare page the tools
        super().showEvent(event)
        self.single.refresh_tools(active_tool(self.client.status))
        self.jog_panel.set_spindle(self.library.limits().spindle, saved_spindle_rpm())
        if self.library.machine_model is not None:
            self.jog_panel.set_increments(self.library.machine_model.used_increments())
        self.load_program()

    ############################### Single cycle

    def show_single(self, single):
        self.left_stack.setCurrentIndex(1 if single else 0)
        self.show_preview()

    def show_preview(self):
        # the single cycle over the program while its tab is shown
        shown = self.single_tab.isChecked() and self.single.cycle is not None
        self.visualization.set_preview((self.single.cycle, self.single.tool_radius()) if shown else None)
        self.update_buttons()

    def run_single(self):
        if not self.can_send() or self.single.errors():
            return
        cycle = self.single.cycle
        number = self.single.tool_number()
        change = (tr("The machine changes to T{number} first.") if number != self.single.machine_tool else
                  tr("It runs with T{number}, the tool the machine has.")).format(number=number)
        if number != self.single.machine_tool:
            change += " " + self.tool_change_note()
        answer = QMessageBox.question(self, tr("Run Cycle"),
                                      tr("Run {cycle} on the machine?").format(cycle=cycle.name) + f"\n\n{change}\n"
                                      + tr("The machine uses the work zero and the rotary position it has now."),
                                      QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if answer != QMessageBox.Yes:
            return
        self.job = (f"{UPLOAD_FOLDER}/{SINGLE_FILE}", {})
        entry = self.single.history_entry() # as it is sent, the inputs can change during the upload
        self.client.upload(SINGLE_FILE, self.single.job_text(), start=True,
                           callback=lambda ok: self.single.remember(entry) if ok else None)

    def add_single(self):
        # a copy into the program below the selected cycle, an undo step of the program page
        copy = deepcopy(self.single.cycle)
        row = self.handler.insert_cycles([copy])
        self.main_page.load_all(row)
        self.load_program()
        self.messages.add_message(tr("Added {cycle} to the program.").format(cycle=self.handler.active_program.label(row)), False)

    def load_program(self):
        program = self.handler.active_program
        self.program_label.setText(program.name + (" *" if self.handler.modified() else ""))
        self.cycles_list.fill(program, self.handler.active_cycle_index, self.handler.selected_indices)
        self.program_starts = None # the program may have changed
        self.visualization.refresh()
        self.update_status()

    def cycle_clicked(self):
        # like on the program page: Ctrl and Shift select several, the one clicked last is the active one
        rows = self.cycles_list.selected_rows()
        row = self.cycles_list.currentRow()
        if rows and row not in rows:
            row = rows[-1]
        self.select(row, rows)

    def cycle_view_clicked(self, row):
        self.cycles_list.fill(self.handler.active_program, row, [row])
        self.select(row, [row])

    def select(self, row, rows):
        if 0 <= row < len(self.handler.active_program.program_array):
            self.handler.set_active_cycle(row)
            self.handler.selected_indices = set(rows) | {row}
        self.visualization.refresh()
        self.update_buttons()

    def selected_cycle_rows(self):
        # the selected rows that are cycles the machine runs: not a stock, not turned off. A pattern with the cycles
        # in it, a single cycle of a pattern runs with all its copies
        program = self.handler.active_program
        cycles = program.program_array
        rows = [row for row in self.cycles_list.selected_rows() if 0 < row < len(cycles)]
        return [row for row in program.block_rows(rows) if cycles[row].enabled and not cycles[row].starts_operation]

    ############################### Sending

    def connect_clicked(self):
        address = self.address_input.text().strip()
        settings().setValue(ADDRESS_KEY, address)
        self.client.set_address(address)
        self.update_status()

    def mainsail_url(self):
        # the web interface on the normal web port of the machine, also when Moonraker is reached on its own port
        host = self.address_input.text().strip().partition(":")[0]
        return f"http://{host}/" if host else ""

    def open_mainsail(self):
        url = self.mainsail_url()
        if url:
            QDesktopServices.openUrl(QUrl(url))

    def can_send(self):
        return self.client.ready() and not self.client.busy()

    def send_program(self):
        # the job is written from the program as it is, saved or not. With several operations that of the selected cycle
        program, row = self.handler.active_program, self.handler.active_cycle_index
        operation = program.operation(row)
        what = (tr("the program") if len(program.operations()) == 1 else
                tr("operation {number} of the program").format(number=program.operation_number(row) + 1))
        self.send(program.job_name(row), operation[1:], None, what)

    def send_selected(self):
        rows = self.selected_cycle_rows()
        program = self.handler.active_program
        if len({program.operation_number(row) for row in rows}) > 1:
            QMessageBox.information(self, tr("Send to Machine"), tr("The selected cycles belong to several operations. "
                                    "The part is clamped again between them, select only cycles of one."))
        elif rows:
            self.send(SELECTED_FILE, rows, rows, tr("the selected cycles"))

    def start_from_selected(self):
        rows = self.selected_cycle_rows()
        if rows:
            program = self.handler.active_program
            later = list(range(rows[0], program.operation(rows[0]).stop))
            self.send(FROM_FILE, later, later, tr("the program from cycle {number} on").format(number=rows[0]),
                      continues=True)

    def send(self, file_name, rows, job_rows, what, continues = False):
        # checks the cycles, asks and uploads the job. job_rows: the cycles of a partial job, None for the program,
        # continues: they are the rest of the program (Program.gcode_text)
        program = self.handler.active_program
        if not self.can_send():
            return
        problems = [f"{program.label(row)}: " + " ".join(error.text for error in program.errors(row, self.library))
                    for row in rows if program.errors(row, self.library)]
        if problems:
            QMessageBox.warning(self, tr("Send to Machine"), tr("The machine would stop the job at these cycles, "
                                "correct them on the program page first:") + "\n\n" + "\n\n".join(problems))
            return
        datum = program.stock_at(rows[0]).saved_datum()
        zero = None if datum is None else self.saved_zero(datum)
        if datum is not None and zero is None:
            QMessageBox.warning(self, tr("Send to Machine"), self.datum_missing(rows[0], datum))
            return
        warnings = [warning for warning in program.save_warnings(self.library, rows[0])
                    if any(warning.startswith(program.label(row) + ":") for row in rows)]
        text, starts = program.gcode_text(self.library, rows[0], job_rows, continues)
        tool = program.active_tool(rows[0] - 1) if job_rows else None
        details = [tr("Starts with tool T{number}.").format(number=tool) if tool is not None else
                   tr("The program changes the tool itself.") if job_rows is None else
                   tr("No tool change before these cycles, the machine keeps its current tool.")]
        details.append(tr("The machine uses the work zero it has now.") if zero is None else
                       tr("Loads the work zero Datum {number}: machine coordinates X{x} Y{y} Z{z}.").format(
                           number=datum, **{axis: f"{round(value, 3) + 0.0:g}" for axis, value in zip("xyz", zero)}))
        if len(program.operations()) > 1:
            clamp = (tr("Clamp the part for operation {number} and set its zero first.") if zero is None else
                     tr("The part for operation {number} has to be clamped at this zero."))
            details.append(clamp.format(number=program.operation_number(rows[0]) + 1))
        if "\nM6 T" in text:
            details.append(self.tool_change_note())
        if warnings:
            details.append(tr("Warnings:") + "\n" + "\n".join(warnings))
        answer = QMessageBox.question(self, tr("Send to Machine"),
                                      tr("Run {what} ({file}) on the machine?").format(
                                          what=what, file=os.path.basename(file_name)) + "\n\n"
                                      + "\n".join(details), QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if answer != QMessageBox.Yes:
            return
        self.job = (f"{UPLOAD_FOLDER}/{file_name}", starts)
        self.client.upload(file_name, text, start=True)

    def send_all(self):
        # all operations in one job (Backend/operationOrder.py)
        program = self.handler.active_program
        title = tr("Send to Machine")
        if not self.can_send():
            return
        operations = program.operations()
        problems = [f"{program.label(row)}: " + " ".join(error.text for error in errors)
                    for row in range(len(program.program_array)) if (errors := program.errors(row, self.library))]
        if problems:
            QMessageBox.warning(self, title, tr("The machine would stop the job at these cycles, "
                                "correct them on the program page first:") + "\n\n" + "\n\n".join(problems))
            return
        chunks = operationOrder.plan(program)
        used = sorted({chunk.operation for chunk in chunks})
        problem = operationOrder.problem(program)
        if len(used) < 2:
            problem = tr("Only one operation has cycles that mill, send it on its own.")
        zeros = {}
        for index in used if not problem else ():
            datum = program.stock_at(operations[index].start).saved_datum()
            zeros[index] = self.saved_zero(datum)
            if zeros[index] is None:
                problem = self.datum_missing(operations[index].start, datum)
                break
        top = self.client.value("toolhead", "axis_maximum")
        if not problem and not top:
            problem = tr("The machine doesn't report its highest Z.")
        if not problem and operationOrder.tool_changes(chunks) > 1 and not self.client.stops_for_tools():
            problem = self.tool_change_note()
        if problem:
            QMessageBox.warning(self, title, problem)
            return
        # one line per tool, the runs of the operations with it in their order
        lines, tool = [], None
        for chunk in chunks:
            if chunk.tool != tool:
                lines.append(f"T{chunk.tool}:  ")
                tool = chunk.tool
            else:
                lines[-1] += ",  "
            numbers = [row for row in chunk.rows if program.program_array[row].makes_toolpath()] or chunk.rows
            span = f"{numbers[0]}" if len(numbers) == 1 else f"{numbers[0]} - {numbers[-1]}"
            lines[-1] += tr("operation {number} ({cycles})").format(number=chunk.operation + 1, cycles=span)
        details = [tr("Run all operations in one job?") + " " + self.tool_change_note(),
                   tr("Tools put in: {count}. The order (operation and its cycles):").format(
                       count=operationOrder.tool_changes(chunks)) + "\n" + "\n".join(lines),
                   "\n".join([tr("All parts have to be clamped at these zeros:")] + [
                       tr("{stock}: Datum {number}, machine coordinates X{x} Y{y} Z{z}").format(
                           stock=program.label(operations[index].start), number=program.stock_at(operations[index].start).saved_datum(),
                           **{axis: f"{round(value, 3) + 0.0:g}" for axis, value in zip("xyz", zeros[index])}) for index in used]),
                   tr("Between the parts the tool goes up to the highest Z. The simulation shows one operation at a time: check "
                      "yourself that tool and spindle clear the other parts and the clamps.")]
        warnings = operationOrder.warnings(program, chunks, zeros)
        for index in used:
            warnings += program.save_warnings(self.library, operations[index].start)
        if warnings:
            details.append(tr("Warnings:") + "\n" + "\n".join(warnings))
        if QMessageBox.question(self, title, "\n\n".join(details), QMessageBox.Yes | QMessageBox.Cancel,
                                QMessageBox.Cancel) != QMessageBox.Yes:
            return
        text, starts = program.all_operations_text(self.library, chunks, top[2])
        self.job = (f"{UPLOAD_FOLDER}/{program.all_job_name}", starts)
        self.client.upload(program.all_job_name, text, start=True)

    def tool_change_note(self):
        # what the machine does at M6, for the questions before a job starts
        if self.client.stops_for_tools():
            return tr("For another tool the machine goes up and waits for Resume.")
        return tr("The macros on the machine are older: it doesn't stop for changing the tool. Copy Tool.cfg and macros.cfg "
                  "to the machine and restart Klipper.")

    def datum_missing(self, row, number):
        # row: a cycle of the operation whose saved zero the machine doesn't have
        program = self.handler.active_program
        return tr("{stock} uses Datum {number}, which isn't saved on the machine yet. Set X, Y and Z to 0 at the zero of the part, "
                  "then press Save beside Datum {number} on the right.").format(
                      stock=program.label(program.operation(row).start), number=number)

    def saved_zero(self, number):
        # machine coordinates of a zero saved on the machine (Save_Current_Coord_Sys), None if there is none
        variables = self.client.value("save_variables", "variables") or {}
        try:
            return [float(variables[f"coord_offset_{axis}{number}"]) for axis in "xyz"]
        except (KeyError, TypeError, ValueError):
            return None

    def cancel_clicked(self):
        answer = QMessageBox.question(self, tr("Cancel Job"), tr("Stop the job on the machine?"),
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            self.client.cancel()

    def update_tool_prompt(self):
        # the prompt of the app follows the machine, which can also have been told to go on in Mainsail
        number = self.client.waiting_tool()
        prompt = self.tool_prompt
        if number is None:
            if prompt is not None and prompt.number is not None:
                prompt.finish()
            return
        if prompt is None:
            # over the whole window, on every page
            prompt = self.tool_prompt = ToolChangePrompt(self.window())
            prompt.resumeRequested.connect(self.resume_from_prompt)
            prompt.cancelRequested.connect(self.cancel_clicked)
        if prompt.number != number: # a prompt the user closed stays closed, the buttons of the page work too
            tool = self.library.get(number)
            radius = machine_tool_radius(self.client.status, number)
            prompt.ask(number, self.library.label(tool) if tool is not None else f"T{number}",
                       None if radius is None else 2 * radius, tool_value(self.client.status, number, "length"))
            QApplication.alert(self.window())

    def resume_from_prompt(self):
        self.tool_prompt.set_waiting(False)
        self.client.resume(lambda result, error: self.tool_prompt.set_waiting(True)) # after an error it can be pressed again

    ############################### Status

    def update_buttons(self):
        client = self.client
        state = client.job_state() if client.ready() else ""
        has_selection = bool(self.selected_cycle_rows())
        self.send_program_button.setEnabled(self.can_send() and len(self.handler.operation()) > 1)
        # with several operations it says which one it sends
        program = self.handler.active_program
        several = len(program.operations()) > 1
        self.send_program_button.setText(tr("Send Operation {number}").format(
            number=program.operation_number(self.handler.active_cycle_index) + 1) if several else tr("Send Program"))
        self.send_all_button.setVisible(several)
        self.send_all_button.setEnabled(self.can_send())
        self.send_selected_button.setEnabled(self.can_send() and has_selection)
        self.start_from_button.setEnabled(self.can_send() and has_selection)
        self.pause_button.setEnabled(state == "printing")
        self.resume_button.setEnabled(state == "paused")
        # one place for both, only one of them can be used
        self.pause_button.setVisible(state != "paused")
        self.resume_button.setVisible(state == "paused")
        self.cancel_button.setEnabled(state in ("printing", "paused"))
        self.jog_panel.set_enabled(self.can_send())
        self.single.set_enabled(self.can_send())
        self.messages.set_enabled(client.ready())

    def update_status(self):
        client = self.client
        if not client.host:
            connection = (f"<span style='color: {Colors.text_disabled};'>○</span> "
                          + tr("Not connected: enter the address of the machine"))
        elif not client.connected:
            connection = (f"<span style='color: {Colors.error};'>●</span> "
                          + tr("Connecting to {host} …").format(host=client.host))
        elif client.klippy_state != "ready":
            connection = (f"<span style='color: {Colors.error};'>●</span> "
                          + tr("{host}: Klipper is {state}").format(host=client.host, state=client.klippy_state))
        else:
            connection = (f"<span style='color: {Colors.success};'>●</span> "
                          + tr("{host}: ready").format(host=client.host))
        parts = [connection]
        if client.ready():
            state = client.job_state()
            job = JOB_STATES.get(state, state)
            if client.job_file():
                job += f": {client.job_file()}"
            if state in ("printing", "paused"):
                progress = client.value("virtual_sdcard", "progress", 0) or 0
                job += f" {progress * 100:.0f} %"
                self.progress.setValue(round(progress * 1000))
            parts.append(job)
            if client.waiting_tool() is not None:
                parts.append(f"<b>{tr('Put in T{number}, then Resume').format(number=client.waiting_tool())}</b>")
            running = self.running_row()
            if running >= 0:
                parts.append(tr("Cycle {cycle}").format(cycle=html.escape(self.handler.active_program.label(running))))
            if running >= 0 and self.isVisible() and running not in self.handler.operation() and client.job_file().endswith(
                    f"/{self.handler.active_program.all_job_name}"):
                self.cycle_view_clicked(running) # the job went on with another part, the views show that one
            self.cycles_list.set_running(running)
            speed = client.value("gcode_move", "speed_factor")
            if speed is not None:
                parts.append(tr("Feed {percent} %").format(percent=f"{speed * 100:.0f}"))
        else:
            self.cycles_list.set_running(-1)
        self.progress.setVisible(client.ready() and client.busy())
        self.status_label.setText(" &nbsp;·&nbsp; ".join(parts))
        self.connect_button.setText(tr("Reconnect") if client.host else tr("Connect"))
        self.mainsail_button.setEnabled(bool(self.mainsail_url()))
        self.update_machine_info()
        self.update_position()
        self.update_buttons()
        self.update_tool_prompt()

    def running_row(self):
        # the cycle of the program the machine runs, -1 if no job of this program runs. The machine reports the start
        # of the line it reads (a little ahead of the moves), the job knows where each cycle starts
        client = self.client
        if not client.busy():
            return -1
        file = client.job_file()
        program = self.handler.active_program
        if self.job is not None and file == self.job[0]:
            starts = self.job[1]
        elif (start := next((rows.start for rows in program.operations()
                             if file == f"{UPLOAD_FOLDER}/{program.job_name(rows.start)}"), None)) is not None:
            # sent before (or from Mainsail): the offsets of the program as it is now
            if self.program_starts is None or self.program_starts[0] != file:
                self.program_starts = (file, program.gcode_text(self.library, start)[1])
            starts = self.program_starts[1]
        else:
            return -1
        position = client.value("virtual_sdcard", "file_position", 0) or 0
        started = [row for row, offset in starts if offset <= position]
        # another program can have been loaded since the job was sent
        return started[-1] if started and started[-1] < len(program.program_array) else -1

    def update_position(self):
        # the tool in the views and the positions in numbers
        status = self.client.status if self.client.ready() else {}
        position = tool_position(status)
        if position is None:
            self.visualization.set_live(None)
            self.position_label.setText("")
            return
        number = active_tool(status)
        if number != self.single.machine_tool:
            self.single.refresh_tools(number)
        radius = machine_tool_radius(status, number)
        if radius is None and number is not None and self.library.geometry(number) is not None:
            radius = self.library.geometry(number).values["diameter"] / 2
        self.visualization.set_live((position, radius or TOOL_RADIUS))
        frame = position.frame
        rows = [(tr("Program"), position.program), (tr("Machine"), position.machine)]
        text = "<table cellspacing='4'><tr><td></td>" + "".join(f"<td align='right'>{axis_letter(a)}</td>" for a in "XYZ")
        text += "</tr>"
        for name, values in rows:
            text += f"<tr><td><b>{name}</b></td>" + "".join(f"<td align='right'>{v:.3f}</td>" for v in values) + "</tr>"
        text += "</table>"
        if frame.turned():
            text += (f"<b>{tr('Turned:')}</b> {axis_letter('A')} {frame.a:g}°  {axis_letter('B')} {frame.b:g}°  "
                     f"{axis_letter('C')} {frame.c:g}°")
        self.position_label.setText(text)

    def update_machine_info(self):
        client = self.client
        lines = []
        if client.ready():
            message = client.value("webhooks", "state_message", "")
            tool = active_tool(client.status)
            lines.append(f"<b>{tr('Active tool:')}</b> {tr('none') if tool is None else f'T{tool}'}")
            homed = (client.value("toolhead", "homed_axes", "") or "").upper()
            lines.append(f"<b>{tr('Homed axes:')}</b> {homed or tr('none')}")
            job_message = client.value("print_stats", "message", "")
            if job_message:
                lines.append(f"<b>{tr('Job:')}</b> {job_message}")
            if message and client.klippy_state != "ready":
                lines.append(message)
        elif client.connected:
            lines.append(client.value("webhooks", "state_message", "") or tr("Klipper is {state}.").format(state=client.klippy_state))
        self.machine_label.setText("<br>".join(lines))
