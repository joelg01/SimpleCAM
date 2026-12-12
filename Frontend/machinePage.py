import html
import os

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QAbstractItemView, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, \
    QProgressBar, QPushButton, QVBoxLayout, QWidget

from Frontend.colors import Colors
from Frontend.CustomElements.bottomBar import ActionBar
from Frontend.CustomElements.cycleIcon import ICON_SIZE, cycle_icon
from Frontend.CustomElements.panelRow import panel_row
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget
from Frontend.CustomElements.visualizationPanel import VisualizationPanel
from Frontend.moonraker import MoonrakerClient, UPLOAD_FOLDER
from Frontend.recentPrograms import settings

ADDRESS_KEY = "machine_address" # in the settings of the user, like the recent programs
UPDATE_MS = 100 # the page shows the status at most this often, the machine sends it more often while moving
SELECTED_FILE = "_selected_cycles.gcode" # the jobs of single cycles, overwritten by the next one
FROM_FILE = "_from_cycle.gcode"
JOB_STATES = {"standby": "No job", "printing": "Running", "paused": "Paused", "complete": "Finished",
              "cancelled": "Cancelled", "error": "Stopped by an error"}
OFF_COLOR = "#5f7f8c" # a turned off cycle, like in the cycle list of the program page


class MachineCycleList(QListWidget):
    """The cycles of the program on the machine page: selectable (several with Ctrl and Shift), not editable"""
    def __init__(self):
        super().__init__()
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.setStyleSheet(f"""
            QListWidget {{ outline: 0; }}
            QListWidget::item {{ padding: 4px; }}
            QListWidget::item:hover {{ background-color: {Colors.background_light}; }}
            QListWidget::item:selected {{ background-color: {Colors.background_label}; color: white; }}
        """)

    def fill(self, program, active, selected):
        self.blockSignals(True)
        self.clear()
        for row, cycle in enumerate(program.program_array):
            self.addItem(program.label(row))
            item = self.item(row)
            item.setIcon(cycle_icon(cycle, pixel_ratio=self.devicePixelRatioF()))
            if not cycle.enabled:
                font = item.font()
                font.setItalic(True)
                item.setFont(font)
                item.setForeground(QColor(OFF_COLOR))
                item.setToolTip("Turned off, the machine skips it")
        if 0 <= active < self.count():
            self.setCurrentRow(active)
        for row in selected:
            if 0 <= row < self.count():
                self.item(row).setSelected(True)
        self.blockSignals(False)

    def selected_rows(self):
        return sorted(self.row(item) for item in self.selectedItems())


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
        self.job = None # (file below the gcodes folder, {row: byte offset}) of the job sent last

        # status bar: connection, job, feed
        self.status_label = QLabel()
        self.status_label.setTextFormat(Qt.RichText)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(160)
        status_bar = QWidget()
        status_bar.setAttribute(Qt.WA_StyledBackground)
        status_bar.setStyleSheet(f"background-color: {Colors.background_label}; color: black;")
        status_row = QHBoxLayout(status_bar)
        status_row.setContentsMargins(8, 4, 8, 4)
        status_row.addWidget(self.status_label, 1)
        status_row.addWidget(self.progress)

        # the program: its cycles to select what to send
        cycles_widget = UserInteractWidget()
        cycles_box = QVBoxLayout(cycles_widget)
        cycles_box.setContentsMargins(0, 0, 0, 0)
        self.program_label = UserBigLabel("Program")
        cycles_box.addWidget(self.program_label)
        self.cycles_list = MachineCycleList()
        cycles_box.addWidget(self.cycles_list)

        self.visualization = VisualizationPanel(self.handler, library, editable=False)

        # the machine: where it is and its state
        machine_widget = UserNoInteractWidget()
        machine_box = QVBoxLayout(machine_widget)
        machine_box.setContentsMargins(0, 0, 0, 0)
        machine_box.addWidget(UserBigLabel("Machine"))
        address_row = QHBoxLayout()
        address_row.setContentsMargins(6, 4, 6, 0)
        self.address_input = QLineEdit(settings().value(ADDRESS_KEY, "") or "")
        self.address_input.setPlaceholderText("IP address, e.g. 192.168.1.50")
        self.address_input.setToolTip("Address of the machine (Moonraker). Port 7125 unless given as address:port")
        self.connect_button = QPushButton("Connect")
        self.connect_button.setStyleSheet(f"background-color: {Colors.background_button};")
        address_row.addWidget(self.address_input, 1)
        address_row.addWidget(self.connect_button)
        machine_box.addLayout(address_row)
        self.machine_label = QLabel()
        self.machine_label.setTextFormat(Qt.RichText)
        self.machine_label.setWordWrap(True)
        self.machine_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.machine_label.setStyleSheet("padding: 6px; font-weight: normal;")
        machine_box.addWidget(self.machine_label)
        machine_box.addStretch()

        middle_widget, _ = panel_row([(cycles_widget, 200, 150), (self.visualization, None, 300),
                                      (machine_widget, 260, 220)])

        layout = QVBoxLayout(self)
        layout.addWidget(status_bar)
        layout.addWidget(middle_widget)

        # actions in the bottom bar of the window
        self.send_program_button = PushButton("Send Program")
        self.send_selected_button = PushButton("Send Selected")
        self.start_from_button = PushButton("Start from Selected")
        self.pause_button = PushButton("Pause")
        self.resume_button = PushButton("Resume")
        self.cancel_button = PushButton("Cancel")
        self.actions = ActionBar([self.send_program_button, self.send_selected_button, self.start_from_button,
                                  self.pause_button, self.resume_button, self.cancel_button])
        for button, tip in ((self.send_program_button, "Save the program, upload it to the machine and start it"),
                            (self.send_selected_button, "Run only the selected cycles, with the tool and rotary "
                                                        "position they have in the program"),
                            (self.start_from_button, "Run the program from the first selected cycle to the end, "
                                                     "with the tool and rotary position it has there"),
                            (self.pause_button, "Pause the job, the machine stops after the current move"),
                            (self.resume_button, "Continue the paused job"),
                            (self.cancel_button, "Stop the job")):
            button.setToolTip(tip)

        self.send_program_button.clicked.connect(self.send_program)
        self.send_selected_button.clicked.connect(self.send_selected)
        self.start_from_button.clicked.connect(self.start_from_selected)
        self.pause_button.clicked.connect(self.client.pause)
        self.resume_button.clicked.connect(self.client.resume)
        self.cancel_button.clicked.connect(self.cancel_clicked)
        self.connect_button.clicked.connect(self.connect_clicked)
        self.address_input.returnPressed.connect(self.connect_clicked)
        self.cycles_list.itemClicked.connect(self.cycle_clicked)
        self.cycles_list.itemSelectionChanged.connect(self.update_buttons)
        for view in self.visualization.views_2d():
            view.cycleClicked.connect(self.cycle_view_clicked)
        self.client.connectionChanged.connect(lambda connected: self.update_status())
        self.client.klippyStateChanged.connect(lambda state: self.update_status())
        self.client.statusChanged.connect(lambda status: self.update_timer.start())
        self.client.message.connect(self.show_message)
        # the status comes in many small updates while the machine moves, the page shows them together
        self.update_timer = QTimer(self)
        self.update_timer.setSingleShot(True)
        self.update_timer.setInterval(UPDATE_MS)
        self.update_timer.timeout.connect(self.update_status)
        self.last_message = ("", False)

        if self.address_input.text().strip():
            self.client.set_address(self.address_input.text())
        self.update_status()

    ############################### Program and selection

    def showEvent(self, event):
        # the program page may have changed the program or the selection
        super().showEvent(event)
        self.load_program()

    def load_program(self):
        program = self.handler.active_program
        self.program_label.setText(program.name + (" *" if self.handler.modified() else ""))
        self.cycles_list.fill(program, self.handler.active_cycle_index, self.handler.selected_indices)
        self.visualization.refresh()
        self.update_buttons()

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
        # the selected rows that are cycles the machine runs: not the stock, not turned off
        cycles = self.handler.active_program.program_array
        return [row for row in self.cycles_list.selected_rows() if 0 < row < len(cycles) and cycles[row].enabled]

    ############################### Sending

    def connect_clicked(self):
        address = self.address_input.text().strip()
        settings().setValue(ADDRESS_KEY, address)
        self.client.set_address(address)
        self.update_status()

    def can_send(self):
        return self.client.ready() and not self.client.busy()

    def send_program(self):
        if not self.main_page.confirm_save_for("Send Program", "send it to the machine"):
            return
        program = self.handler.active_program
        self.send(program.file_name, range(1, len(program.program_array)), None, "the program")

    def send_selected(self):
        rows = self.selected_cycle_rows()
        if rows:
            self.send(SELECTED_FILE, rows, rows, "the selected cycles")

    def start_from_selected(self):
        rows = self.selected_cycle_rows()
        if rows:
            program = self.handler.active_program
            later = list(range(rows[0], len(program.program_array)))
            self.send(FROM_FILE, later, later, f"the program from cycle {rows[0]} on")

    def send(self, file_name, rows, job_rows, what):
        # checks the cycles, asks and uploads the job. job_rows: the cycles of a partial job, None for the program
        program = self.handler.active_program
        if not self.can_send():
            return
        problems = [f"{program.label(row)}: " + " ".join(error.text for error in program.errors(row, self.library))
                    for row in rows if program.errors(row, self.library)]
        if problems:
            QMessageBox.warning(self, "Send to Machine", "The machine would stop the job at these cycles, correct "
                                "them on the program page first:\n\n" + "\n\n".join(problems))
            return
        warnings = [warning for warning in program.save_warnings(self.library)
                    if any(warning.startswith(program.label(row) + ":") for row in rows)]
        text, starts = program.gcode_text(self.library, job_rows)
        tool = program.active_tool(rows[0] - 1 if job_rows else 0)
        details = [f"Starts with tool T{tool}." if tool is not None else
                   "The program changes the tool itself." if job_rows is None else
                   "No tool change before these cycles, the machine keeps its current tool."]
        details.append("The machine uses the work zero it has now.")
        if warnings:
            details.append("Warnings:\n" + "\n".join(warnings))
        answer = QMessageBox.question(self, "Send to Machine",
                                      f"Run {what} ({os.path.basename(file_name)}) on the machine?\n\n"
                                      + "\n".join(details), QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if answer != QMessageBox.Yes:
            return
        self.job = (f"{UPLOAD_FOLDER}/{file_name}", starts)
        self.client.upload(file_name, text, start=True)

    def cancel_clicked(self):
        answer = QMessageBox.question(self, "Cancel Job", "Stop the job on the machine?",
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            self.client.cancel()

    ############################### Status

    def show_message(self, text, error):
        self.last_message = (text, error)
        self.update_status()

    def update_buttons(self):
        client = self.client
        state = client.job_state() if client.ready() else ""
        has_selection = bool(self.selected_cycle_rows())
        self.send_program_button.setEnabled(self.can_send() and len(self.handler.active_program.program_array) > 1)
        self.send_selected_button.setEnabled(self.can_send() and has_selection)
        self.start_from_button.setEnabled(self.can_send() and has_selection)
        self.pause_button.setEnabled(state == "printing")
        self.resume_button.setEnabled(state == "paused")
        self.cancel_button.setEnabled(state in ("printing", "paused"))

    def update_status(self):
        client = self.client
        if not client.host:
            connection = "<span style='color: #555;'>○</span> Not connected: enter the address of the machine"
        elif not client.connected:
            connection = f"<span style='color: {Colors.error};'>●</span> Connecting to {client.host} …"
        elif client.klippy_state != "ready":
            connection = (f"<span style='color: {Colors.error};'>●</span> {client.host}: Klipper is "
                          f"{client.klippy_state}")
        else:
            connection = f"<span style='color: {Colors.success};'>●</span> {client.host}: ready"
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
            speed = client.value("gcode_move", "speed_factor")
            if speed is not None:
                parts.append(f"Feed {speed * 100:.0f} %")
        self.progress.setVisible(client.ready() and client.busy())
        self.status_label.setText(" &nbsp;·&nbsp; ".join(parts))
        self.connect_button.setText("Reconnect" if client.host else "Connect")
        self.update_machine_info()
        self.update_buttons()

    def update_machine_info(self):
        client = self.client
        lines = []
        if client.ready():
            message = client.value("webhooks", "state_message", "")
            variables = client.value("save_variables", "variables", {}) or {}
            tool = variables.get("active_tool")
            lines.append(f"<b>Active tool:</b> {'T' + str(tool) if tool not in (None, '') else 'none'}")
            homed = (client.value("toolhead", "homed_axes", "") or "").upper()
            lines.append(f"<b>Homed axes:</b> {homed or 'none'}")
            job_message = client.value("print_stats", "message", "")
            if job_message:
                lines.append(f"<b>Job:</b> {job_message}")
            if message and client.klippy_state != "ready":
                lines.append(message)
        elif client.connected:
            lines.append(client.value("webhooks", "state_message", "") or f"Klipper is {client.klippy_state}.")
        text, error = self.last_message
        if text:
            color = Colors.error if error else "black"
            lines.append(f"<span style='color: {color};'>{html.escape(text)}</span>")
        self.machine_label.setText("<br>".join(lines))
