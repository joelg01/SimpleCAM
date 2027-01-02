from functools import partial

from PySide6.QtWidgets import QAbstractSpinBox, QButtonGroup, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, \
    QVBoxLayout, QWidget

from Backend.i18n import tr
from Backend.machineModel import next_stop
from Frontend.colors import AXIS_COLORS, Colors, tab_style

STEPS_MM = (0.01, 0.1, 1, 10) # X Y Z
STEPS_DEG = (1, 5, 15, 90) # A B C
JOG_FEED_XY = 1500 # mm/min, like the handwheel
JOG_FEED_Z = 600
JOG_STATE = "simplecam_jog" # the G-code state saved around a jog, so the modes of the machine stay as they were
ROTARY = ("A", "B", "C")
BUTTON_STYLE = tab_style() + f"QPushButton:disabled {{ color: {Colors.text_disabled}; }}"


def axis_style(axis):
    # a light button with the text in the axis color of the handwheel
    return (f"QPushButton {{ background-color: {Colors.background_light}; color: {AXIS_COLORS[axis]}; font-weight: bold; }}"
            f"QPushButton:disabled {{ color: {Colors.text_disabled}; }}")


def jog_command(axis, distance):
    # a relative move of X, Y or Z that leaves the G-code modes (absolute, feed) as they were
    feed = JOG_FEED_Z if axis == "Z" else JOG_FEED_XY
    return (f"SAVE_GCODE_STATE NAME={JOG_STATE}\nG91\nG1 {axis}{distance:.3f} F{feed}\n"
            f"RESTORE_GCODE_STATE NAME={JOG_STATE}")


def rotate_command(axis, angle, point):
    # turns A, B or C to angle, around the rotation point the machine has now, so the program zero stays where it is
    x, y, z = point
    return f"Rotate_Axes {axis}={angle:.3f} X={x:.3f} Y={y:.3f} Z={z:.3f}"


def zero_command(axes):
    # the tool tip becomes 0 on these axes (G92 changes only the axes named)
    return "G92 " + " ".join(f"{axis}0" for axis in axes)


def spindle_command(rpm):
    # 0 stops it
    return f"Set_Spindle_RPM RPM={rpm}"


def spindle_input():
    # a number input for a spindle speed, also of the settings page. Its range is the one of the machine data
    rpm = QSpinBox()
    rpm.setSingleStep(500)
    rpm.setSuffix(" " + tr("rpm"))
    rpm.setCorrectionMode(QAbstractSpinBox.CorrectToNearestValue)
    return rpm


def step_buttons(steps, unit, on_choose):
    # a row of checkable buttons for the step sizes, the chosen one marked like a tab
    row = QHBoxLayout()
    row.setSpacing(2)
    row.addWidget(QLabel(tr("Step {unit}").format(unit=unit)))
    group = QButtonGroup(row)
    buttons = []
    for step in steps:
        button = QPushButton(f"{step:g}")
        button.setCheckable(True)
        button.setStyleSheet(BUTTON_STYLE)
        button.clicked.connect(partial(on_choose, step))
        group.addButton(button)
        row.addWidget(button)
        buttons.append(button)
    buttons[len(buttons) // 2].setChecked(True)
    return row, buttons


class JogPanel(QWidget):
    """
    Moves the machine by hand: X Y Z by a step, A B C by an angle (only the axes the machine has), sets the zero,
    saves and loads datums, runs the spindle (e.g. slowly to touch the part), homes and moves to the resting and the
    tool change position. Sends G-code through the MoonrakerClient
    """
    def __init__(self, client):
        super().__init__()
        self.client = client
        self.increments = {} # axis: degrees between the angles a rotary axis can stop at
        self.step_mm = STEPS_MM[len(STEPS_MM) // 2]
        self.step_deg = STEPS_DEG[len(STEPS_DEG) // 2]
        self.buttons = [] # all buttons that send something, off while the machine can't take commands
        box = QVBoxLayout(self)
        box.setContentsMargins(6, 0, 6, 6)
        box.setSpacing(4)

        box.addWidget(self.title(tr("Jog")))
        row, steps = step_buttons(STEPS_MM, "mm", self.choose_mm)
        box.addLayout(row)
        grid = QGridLayout()
        grid.setSpacing(2)
        # X left and right, Y up and down like the top view, Z on the right
        for text, axis, sign, position in (("Y+", "Y", 1, (0, 1)), ("X−", "X", -1, (1, 0)), ("X+", "X", 1, (1, 2)),
                                           ("Y−", "Y", -1, (2, 1)), ("Z+", "Z", 1, (0, 3)), ("Z−", "Z", -1, (2, 3))):
            button = self.button(text, partial(self.jog, axis, sign), tr("Move {axis} by the step, {sign}").format(axis=axis, sign='+' if sign > 0 else '−'),
                                 axis)
            grid.addWidget(button, *position)
        box.addLayout(grid)

        self.rotary_widget = QWidget()
        rotary_box = QVBoxLayout(self.rotary_widget)
        rotary_box.setContentsMargins(0, 0, 0, 0)
        rotary_box.setSpacing(4)
        row, steps = step_buttons(STEPS_DEG, "°", self.choose_deg)
        rotary_box.addLayout(row)
        rotary_row = QHBoxLayout()
        rotary_row.setSpacing(2)
        self.rotary_buttons = {}
        for axis in ROTARY:
            for sign in (-1, 1):
                button = self.button(f"{axis}{'+' if sign > 0 else '−'}", partial(self.rotate, axis, sign), self.turn_tip(axis), axis)
                rotary_row.addWidget(button)
                self.rotary_buttons.setdefault(axis, []).append(button)
        rotary_box.addLayout(rotary_row)
        box.addWidget(self.rotary_widget)

        self.spindle_title = self.title(tr("Spindle"))
        box.addWidget(self.spindle_title)
        spindle_row = QHBoxLayout()
        spindle_row.setSpacing(2)
        self.rpm = spindle_input() # set_spindle gives its range and value
        self.default_rpm = None
        self.rpm.setToolTip(tr("Spindle speed, within the range of the machine data (Settings)"))
        spindle_row.addWidget(self.rpm, 1)
        spindle_row.addWidget(self.button(tr("Set"), lambda: self.send(spindle_command(self.rpm.value())),
                                          tr("Start the spindle with this speed, or change its speed while it runs. "
                                             "It runs until it is stopped")))
        spindle_row.addWidget(self.button(tr("Stop"), lambda: self.send(spindle_command(0)), tr("Stop the spindle")))
        box.addLayout(spindle_row)

        box.addWidget(self.title(tr("Work Zero")))
        zero_row = QHBoxLayout()
        zero_row.setSpacing(2)
        for axes in ("X", "Y", "Z", "XYZ"):
            zero_row.addWidget(self.button(f"{axes} = 0", partial(self.send, zero_command(axes)),
                                           tr("The tool tip becomes {position} of the program (G92). While the axes "
                                              "are turned it is only valid until the next Rotate_Axes")
                                           .format(position=' '.join(a + '0' for a in axes)),
                                           axes if axes in AXIS_COLORS else None))
        box.addLayout(zero_row)
        datum_row = QHBoxLayout()
        datum_row.setSpacing(2)
        datum_row.addWidget(QLabel(tr("Datum")))
        self.datum = QSpinBox()
        self.datum.setRange(1, 99)
        self.datum.setToolTip(tr("Number of the saved work zero"))
        datum_row.addWidget(self.datum)
        datum_row.addWidget(self.button(tr("Save"), lambda: self.send(f"Save_Current_Coord_Sys DAT={self.datum.value()}"),
                                        tr("Save the current work zero under this number (tool independent)")))
        datum_row.addWidget(self.button(tr("Load"), lambda: self.send(f"Load_Saved_Coord_Sys DAT={self.datum.value()}"),
                                        tr("Make the work zero saved under this number the current one")))
        box.addLayout(datum_row)

        box.addWidget(self.title(tr("Move To")))
        move_row = QHBoxLayout()
        move_row.setSpacing(2)
        move_row.addWidget(self.button(tr("Home"), lambda: self.send("G28"), tr("Home the axes that aren't homed")))
        move_row.addWidget(self.button(tr("Rest"), lambda: self.send("Resting_Position"), tr("The resting position")))
        move_row.addWidget(self.button(tr("Tool Change"), lambda: self.send("Tool_Changing_Position"),
                                       tr("The position to change the tool")))
        box.addLayout(move_row)

    @staticmethod
    def title(text):
        label = QLabel(text)
        label.setStyleSheet(f"color: {Colors.accent}; padding: 4px 0px 0px 0px;")
        return label

    def button(self, text, action, tip, axis = None):
        # axis: a button of one axis gets its color
        button = QPushButton(text)
        button.setStyleSheet(axis_style(axis) if axis else BUTTON_STYLE)
        button.setToolTip(tip)
        button.clicked.connect(action)
        self.buttons.append(button)
        return button

    def choose_mm(self, step):
        self.step_mm = step

    def choose_deg(self, step):
        self.step_deg = step

    def send(self, script, label = None):
        self.client.gcode(script, label=label)

    def jog(self, axis, sign):
        distance = sign * self.step_mm
        self.send(jog_command(axis, distance), tr("Jog {axis} {distance}").format(axis=axis, distance=f"{distance:+g}"))

    def rotate(self, axis, sign):
        frame = self.client.status.get("rotary_frame") or {}
        angle = next_stop(float(frame.get(axis.lower(), 0)), sign * self.step_deg, self.increments.get(axis, 0))
        self.send(rotate_command(axis, angle, frame.get("point") or (0, 0, 0)))

    def turn_tip(self, axis):
        tip = tr("Turn {axis} by the step with Rotate_Axes, around the rotation point it has now").format(axis=axis)
        increment = self.increments.get(axis, 0)
        if increment > 0:
            tip += "\n" + tr("{axis} only stops every {increment}° (machine model): it turns by whole increments, at least "
                             "one").format(axis=axis, increment=f"{increment:g}")
        return tip

    def set_increments(self, increments):
        # of the machine model, they can change while the app runs
        self.increments = increments
        for axis, buttons in self.rotary_buttons.items():
            for button in buttons:
                button.setToolTip(self.turn_tip(axis))

    def set_spindle(self, limits, default):
        # the range of the machine data and the default speed of the settings, both can change while the app runs. A
        # speed typed here stays until the default is changed
        self.rpm.setRange(*(round(value) for value in limits))
        if default != self.default_rpm:
            self.default_rpm = default
            self.rpm.setValue(default)

    def show_spindle(self):
        # whether the spindle runs, as the machine reports it (nothing on a machine without its pin)
        value = self.client.value("output_pin spindle", "value") if self.client.ready() else None
        text = tr("Spindle") if value is None else tr("Spindle: running") if value > 0 else tr("Spindle: off")
        self.spindle_title.setText(text)

    def set_enabled(self, enabled):
        # off while not connected or a job runs. The rotary buttons only for the axes the machine has
        frame = self.client.status.get("rotary_frame") or {}
        present = {axis: bool(frame.get(f"has_{axis.lower()}")) for axis in ROTARY}
        self.rotary_widget.setVisible(any(present.values()))
        self.show_spindle()
        for button in self.buttons:
            button.setEnabled(enabled)
        for axis, buttons in self.rotary_buttons.items():
            for button in buttons:
                button.setVisible(present[axis])
