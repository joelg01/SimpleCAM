import html

from PySide6.QtCore import QElapsedTimer, QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QPainter, QPixmap, QPolygonF, QRegion
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider, QStyle, \
    QStyleOptionSlider, QToolTip, QVBoxLayout, QWidget

from Backend.i18n import tr
from Frontend import appSettings
from Frontend.colors import Colors

FRAME_MS = 33 # between two pictures while it plays
SPEEDS = (0.2, 1, 2, 5, 10, 20, 50, 100) # times the speed of the machine
START_SPEED = 10
BACK_TO_PREVIOUS = 1.0 # s of playing: "previous" this soon after the start of a cycle goes to the one before
MAX_COLLISION_LINES = 15 # in the tooltip of the collisions


def time_text(seconds):
    seconds = int(seconds)
    hours, minutes = seconds // 3600, seconds // 60 % 60
    return f"{hours}:{minutes:02}:{seconds % 60:02}" if hours else f"{minutes}:{seconds % 60:02}"


def player_icon(shape, pixel_ratio):
    # "play", "back" (play backwards), "pause", "previous" or "next" in the text color of the theme
    size = 16
    pixmap = QPixmap(QSize(size, size) * pixel_ratio)
    pixmap.setDevicePixelRatio(pixel_ratio)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(Colors.text))
    if shape in ("previous", "back"): # the mirrored "next" and "play"
        painter.translate(size, 0)
        painter.scale(-1, 1)
    if shape == "pause":
        painter.drawRect(QRectF(3, 2, 3.5, 12))
        painter.drawRect(QRectF(9.5, 2, 3.5, 12))
    else:
        painter.drawPolygon(QPolygonF([QPointF(3, 2), QPointF(13, 8), QPointF(3, 14)]))
        if shape not in ("play", "back"):
            painter.drawRect(QRectF(12, 2, 2, 12))
    painter.end()
    return QIcon(pixmap)


class TimeSlider(QSlider):
    """
    Slider that goes to where it is clicked, the plain one only moves a page towards it. A marker in the color of the
    cycle crosses it where each cycle starts.
    """
    MARKER = 4 # px, width of a marker

    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.marks = [] # (start in s, name, color) of the cycles
        self.collisions = [] # (start, end) in s, a red line over the slider

    def x_of(self, time):
        # where the middle of the handle is at a time
        handle = self.style().pixelMetric(QStyle.PM_SliderLength, None, self)
        return handle / 2 + QStyle.sliderPositionFromValue(self.minimum(), self.maximum(), round(time * 1000),
                                                           max(self.width() - handle, 1))

    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        handle = self.style().subControlRect(QStyle.CC_Slider, option, QStyle.SC_SliderHandle, self)
        painter = QPainter(self)
        painter.setClipRegion(QRegion(self.rect()) - QRegion(handle, QRegion.Ellipse)) # the handle stays in front
        for start, _, color in self.marks:
            # with a darker edge, so that the light colors show on a light background too
            painter.setPen(color.darker(160))
            painter.setBrush(color)
            painter.drawRect(round(self.x_of(start)) - self.MARKER // 2, 1, self.MARKER, self.height() - 2)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(Colors.error))
        for start, end in self.collisions:
            # at least as wide as a marker, over the bottom half
            left, right = round(self.x_of(start)), round(self.x_of(end))
            painter.drawRect(left - 1, self.height() // 2, max(right - left, 1) + 2, self.height() // 2 - 1)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            handle = self.style().pixelMetric(QStyle.PM_SliderLength, None, self)
            self.setValue(QStyle.sliderValueFromPosition(self.minimum(), self.maximum(),
                                                         round(event.position().x() - handle / 2),
                                                         max(self.width() - handle, 1)))
        super().mousePressEvent(event) # the handle is under the mouse now, so it can be dragged on


class CycleMarks(QWidget):
    """
    A tick below the time slider where each cycle starts, with its time where there is room for it. The tooltip of a tick
    names the cycle, a click goes to its start.
    """
    timeClicked = Signal(float) # s

    TICK = 5 # px, height of a tick
    PICK = 5 # px beside a tick that still count as on it
    GAP = 6 # px between two times

    def __init__(self, slider):
        super().__init__()
        self.slider = slider # it lies below it and is as wide
        self.marks = [] # (start in s, name, color) of the cycles
        font = self.font()
        font.setPixelSize(10)
        self.setFont(font)
        self.setFixedHeight(self.TICK + QFontMetrics(font).height())
        self.setMouseTracking(True)

    def set_marks(self, marks):
        self.marks = self.slider.marks = marks
        self.update()
        self.slider.update()

    def mark_at(self, x):
        # the nearest mark within PICK px, None if there is none
        nearest = min(self.marks, key=lambda mark: abs(self.slider.x_of(mark[0]) - x), default=None)
        return nearest if nearest is not None and abs(self.slider.x_of(nearest[0]) - x) <= self.PICK else None

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setPen(QColor(Colors.text))
        metrics = painter.fontMetrics()
        free = 0 # px, from here on there is room for a time
        for start, _, _ in self.marks:
            x = round(self.slider.x_of(start))
            painter.drawLine(x, 0, x, self.TICK - 1)
            text = time_text(start)
            width = metrics.horizontalAdvance(text)
            left = min(max(x - width // 2, 0), self.width() - width)
            if left >= free:
                painter.drawText(left, self.TICK + metrics.ascent(), text)
                free = left + width + self.GAP

    def mouseMoveEvent(self, event):
        over = self.mark_at(event.position().x()) is not None
        self.setCursor(Qt.PointingHandCursor if over else Qt.ArrowCursor)

    def mousePressEvent(self, event):
        mark = self.mark_at(event.position().x())
        if mark is not None and event.button() == Qt.LeftButton:
            self.timeClicked.emit(mark[0])

    def event(self, event):
        if event.type() == QEvent.ToolTip:
            mark = self.mark_at(event.pos().x())
            QToolTip.showText(event.globalPos(), f"{time_text(mark[0])}  {mark[1]}" if mark is not None else "", self)
            return True
        return super().event(event)


class SimulationBar(QWidget):
    """
    The player of the simulation below the views: play and pause, the cycle before and after, the time and the speed.
    It owns the time, stateChanged gives the State of the Timeline whenever it changes (None: nothing to show).
    """
    stateChanged = Signal(object)
    pathToggled = Signal(bool) # the lines of the moves shown or not
    machineToggled = Signal(bool) # the machine model shown or not

    def __init__(self):
        super().__init__()
        self.timeline = None
        self.time = 0.0 # s of the machine
        self.label = str # function row -> text
        self.direction = 1 # while it plays: 1 forwards, -1 backwards
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self.advance)

        ratio = self.devicePixelRatioF()
        self.icons = {shape: player_icon(shape, ratio) for shape in ("play", "back", "pause", "previous", "next")}
        self.previous_button = self.button("previous", tr("Start of the cycle, or the cycle before"), self.previous_cycle)
        self.back_button = self.button("back", tr("Play backwards or pause"), lambda: self.toggle(-1))
        self.play_button = self.button("play", tr("Play or pause"), lambda: self.toggle(1))
        self.next_button = self.button("next", tr("Next cycle"), self.next_cycle)
        self.slider = TimeSlider()
        self.slider.setMinimumWidth(60)
        self.slider.valueChanged.connect(lambda value: self.set_time(value / 1000))
        self.marks = CycleMarks(self.slider)
        self.marks.timeClicked.connect(self.set_time)
        self.time_label = QLabel()
        self.time_label.setToolTip(tr("Calculated from the feeds at 100 %, without acceleration, tool changes and turning "
                                      "the rotary axes: the machine takes longer"))
        self.speed_box = QComboBox()
        self.speed_box.setStyleSheet(f"background-color: {Colors.background_button};")
        self.speed_box.setToolTip(tr("Speed of the simulation, 1x is as fast as the machine"))
        for speed in SPEEDS:
            self.speed_box.addItem(f"{speed:g}x", speed)
        self.speed_box.setCurrentIndex(SPEEDS.index(START_SPEED))
        controls = QHBoxLayout()
        controls.setContentsMargins(4, 2, 4, 0)
        controls.setSpacing(4)
        for widget in (self.previous_button, self.back_button, self.play_button, self.next_button):
            controls.addWidget(widget)
        timeline_box = QVBoxLayout()
        timeline_box.setContentsMargins(0, 0, 0, 0)
        timeline_box.setSpacing(0)
        timeline_box.addWidget(self.slider)
        timeline_box.addWidget(self.marks)
        controls.addLayout(timeline_box, 1)
        controls.addWidget(self.time_label)
        controls.addWidget(self.speed_box)
        self.path_box = QCheckBox(tr("Path"))
        self.path_box.setChecked(True)
        self.path_box.setStyleSheet(f"color: {Colors.text}; font-weight: bold;")
        self.path_box.setToolTip(tr("Ticked: the views show the lines of the moves. "
                                    "Not ticked: only the tool, and in 3D the cut surface"))
        self.path_box.toggled.connect(self.pathToggled)
        controls.addWidget(self.path_box)
        self.machine_box = QCheckBox(tr("Machine"))
        self.machine_box.setChecked(appSettings.saved_machine())
        self.machine_box.setStyleSheet(f"color: {Colors.text}; font-weight: bold;")
        self.machine_box.setToolTip(tr("Ticked: the 3D view shows the machine model with the workpiece on its table, "
                                       "and the axes are checked against their travel"))
        self.machine_box.toggled.connect(appSettings.save_machine) # the next start has it like this
        self.machine_box.toggled.connect(self.machineToggled)
        self.machine_box.hide() # until there is a model
        controls.addWidget(self.machine_box)

        # the running cycle on the left, cut off if it is too long, what the colors mean on the right
        self.cycle_label = QLabel()
        self.cycle_label.setTextFormat(Qt.RichText) # a collision in red after it
        self.cycle_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.skipped_label = QLabel()
        self.skipped_label.setStyleSheet(f"color: {Colors.error};")
        # the collisions the check has found, a click goes to the next one
        self.collisions = []
        self.collision_label = QLabel()
        self.collision_label.setTextFormat(Qt.RichText)
        self.collision_label.linkActivated.connect(lambda _: self.next_collision())
        self.collision_label.hide()
        self.legend = QLabel()
        self.recolor()
        self.legend.setToolTip(tr("The views show the moves that have run, not the ones ahead"))
        info = QHBoxLayout()
        info.setContentsMargins(4, 0, 4, 2)
        info.setSpacing(4)
        info.addWidget(self.cycle_label, 1)
        info.addWidget(self.skipped_label)
        info.addWidget(self.collision_label)
        info.addWidget(self.legend)
        # where the axes of the machine model are, and the cycles that don't fit on the machine
        self.machine_row = QWidget()
        self.machine_label = QLabel()
        self.machine_label.setTextFormat(Qt.RichText)
        self.machine_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.machine_errors = QLabel()
        self.machine_errors.setStyleSheet(f"color: {Colors.error};")
        self.machine_errors.hide()
        machine = QHBoxLayout(self.machine_row)
        machine.setContentsMargins(4, 0, 4, 2)
        machine.setSpacing(4)
        machine.addWidget(self.machine_label, 1)
        machine.addWidget(self.machine_errors)
        self.machine_row.hide()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addLayout(controls)
        box.addLayout(info)
        box.addWidget(self.machine_row)

    def recolor(self):
        # what the colors of the moves mean
        self.legend.setText("&nbsp; ".join(
            f'<span style="color: {color};">&#9644;</span> {html.escape(text)}'
            for color, text in ((Colors.path_cut, tr("Cutting")), (Colors.path_plunge, tr("Plunging")),
                                (Colors.path_travel, tr("Travel")))))

    def button(self, shape, tooltip, action):
        button = QPushButton()
        button.setIcon(self.icons[shape])
        button.setFixedSize(28, 26)
        button.setStyleSheet(f"background-color: {Colors.background_button};")
        button.setToolTip(tooltip)
        button.clicked.connect(action)
        return button

    def hideEvent(self, event):
        super().hideEvent(event)
        self.pause() # also when another page is shown

    def set_timeline(self, timeline, label, color, restart):
        # the moves of the program after a change, label and color: functions row -> text and RGB of the cycle.
        # restart: another program
        self.timeline = timeline
        self.label = label
        if restart or not timeline.runs:
            self.pause()
        if restart:
            self.time = 0.0
        for widget in (self.previous_button, self.back_button, self.play_button, self.next_button, self.slider):
            widget.setEnabled(bool(timeline.runs))
        self.slider.blockSignals(True)
        self.slider.setMaximum(round(timeline.duration * 1000))
        self.slider.blockSignals(False)
        self.marks.set_marks([(run.start, label(run.row), QColor(*color(run.row))) for run in timeline.runs])
        skipped = timeline.skipped
        self.skipped_label.setVisible(bool(skipped))
        self.skipped_label.setText(tr("Not simulated: {count}").format(count=len(skipped)))
        self.skipped_label.setToolTip("\n".join([tr("The moves of these cycles can't be calculated:"),
                                                 *(f"{label(row)}: {reason}" for row, reason in skipped)]))
        self.set_time(self.time)

    def set_time(self, time):
        if self.timeline is None:
            return
        self.time = min(max(time, 0.0), self.timeline.duration)
        self.slider.blockSignals(True)
        self.slider.setValue(round(self.time * 1000))
        self.slider.blockSignals(False)
        self.time_label.setText(f"{time_text(self.time)} / {time_text(self.timeline.duration)}")
        state = self.timeline.state(self.time)
        if state is not None:
            text = self.label(state.row) + (f"  -  {state.feed:.0f} mm/min" if state.feed else "")
        elif self.timeline.skipped:
            text = self.timeline.skipped[0].reason # usually the same one for all
        else:
            text = tr("The program has no moves to simulate")
        active = self.active_collisions()
        self.cycle_label.setText(html.escape(text) + "".join(f'  -  <span style="color: {Colors.error};">'
                                                             f'{html.escape(collision.text)}</span>' for collision in active[:2]))
        self.cycle_label.setToolTip("\n".join([text, *(collision.text for collision in active)]))
        self.stateChanged.emit(state)

    ############################### collisions

    def set_collisions(self, collisions, checking):
        # the Collisions of Backend/collisions.py, checking: a check is still running
        self.collisions = collisions
        self.slider.collisions = [(collision.start, collision.end) for collision in collisions]
        self.slider.update()
        # one line per cycle and kind of collision
        found = {}
        for collision in collisions:
            found.setdefault((collision.row, collision.text), collision)
        lines = [f"{time_text(collision.start)}  {self.label(collision.row)}: {collision.text}"
                 for collision in list(found.values())[:MAX_COLLISION_LINES]]
        if len(found) > MAX_COLLISION_LINES:
            lines.append(tr("and {count} more").format(count=len(found) - MAX_COLLISION_LINES))
        if found:
            text = tr("Collisions: {count}").format(count=len(found))
            self.collision_label.setText(f'<a href="next" style="color: {Colors.error}; text-decoration: none;">'
                                         f'{html.escape(text)}</a>' + ("&nbsp;…" if checking else ""))
            self.collision_label.setToolTip("\n".join([tr("Click: the next collision"), *lines]))
        elif checking:
            self.collision_label.setText(html.escape(tr("Checking for collisions…")))
            self.collision_label.setToolTip(tr("The moves are checked for collisions of the tool with the material and of "
                                               "the parts of the machine model"))
        self.collision_label.setVisible(bool(found) or checking)
        self.set_time(self.time)

    def active_collisions(self):
        # the Collisions at the time shown; one that only lasts a moment within the time of a picture
        margin = max(FRAME_MS / 1000 * self.speed_box.currentData(), 1e-3)
        return [collision for collision in self.collisions if collision.start - margin <= self.time <= collision.end + margin]

    def next_collision(self):
        # to the start of the next collision, after the last one to the first again
        later = [collision.start for collision in self.collisions if collision.start > self.time + 1e-3]
        if self.collisions:
            self.pause()
            self.set_time(later[0] if later else self.collisions[0].start)

    ############################### machine model

    def set_machine_available(self, available):
        self.machine_box.setVisible(available)
        self.set_machine_errors([])

    def set_machine_errors(self, errors):
        # (cycle, reason) of the cycles the machine can't run
        self.machine_errors.setVisible(bool(errors))
        self.machine_errors.setText(tr("Doesn't fit on the machine: {count}").format(count=len(errors)))
        self.machine_errors.setToolTip("\n".join(f"{name}: {reason}" for name, reason in errors))

    def show_machine_position(self, values, past = (), problem = ""):
        # values: axis -> position, past: the axes past their travel, in red. None hides the row
        self.machine_row.setVisible(values is not None)
        if values is None:
            return
        texts = []
        for axis, value in values.items():
            text = f"{axis}&nbsp;{value + 0.0:.1f}"
            texts.append(f'<span style="color: {Colors.error};">{text}</span>' if axis in past else text)
        if problem:
            texts.append(f'<span style="color: {Colors.error};">{html.escape(problem)}</span>')
        self.machine_label.setText("&nbsp;&nbsp; ".join(texts))
        self.machine_label.setToolTip(html.escape(problem) if problem else
                                      tr("Axis positions of the machine model, red past their travel. They depend on where "
                                         "the model has the workpiece, the real machine uses its own zero"))

    ############################### playing

    def toggle(self, direction):
        # the button of the direction that plays pauses, the other one turns around
        if self.timer.isActive() and direction == self.direction:
            self.pause()
        else:
            self.play(direction)

    def play(self, direction = 1):
        if self.timeline is None or not self.timeline.runs:
            return
        if direction < 0 and self.time <= 0.0:
            self.set_time(self.timeline.duration) # again from the end
        elif direction > 0 and self.time >= self.timeline.duration:
            self.set_time(0.0) # again from the start
        self.direction = direction
        if not self.timer.isActive():
            self.clock.start()
            self.timer.start()
        self.play_button.setIcon(self.icons["pause" if direction > 0 else "play"])
        self.back_button.setIcon(self.icons["pause" if direction < 0 else "back"])

    def pause(self):
        self.timer.stop()
        self.play_button.setIcon(self.icons["play"])
        self.back_button.setIcon(self.icons["back"])

    def advance(self):
        # by the time that really passed, so a slow picture doesn't slow the simulation down
        passed = self.clock.restart() / 1000
        if self.slider.isSliderDown():
            return # the mouse holds the time
        self.set_time(self.time + self.direction * passed * self.speed_box.currentData())
        if self.time <= 0.0 if self.direction < 0 else self.time >= self.timeline.duration:
            self.pause()

    def previous_cycle(self):
        index = self.timeline.run_index(self.time)
        margin = BACK_TO_PREVIOUS * self.speed_box.currentData() if self.timer.isActive() else 1e-3
        if self.time - self.timeline.runs[index].start <= margin:
            index = max(index - 1, 0)
        self.set_time(self.timeline.runs[index].start)

    def next_cycle(self):
        runs = self.timeline.runs
        index = self.timeline.run_index(self.time) + 1
        self.set_time(runs[index].start if index < len(runs) else self.timeline.duration)
