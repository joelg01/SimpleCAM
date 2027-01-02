from PySide6.QtCore import Qt, QPoint, QSize, Signal
from PySide6.QtGui import QColor, QBrush, QFont, QFontMetrics
from PySide6.QtWidgets import QMenu, QListWidget, QAbstractItemView, QStyle

from Backend.cycle import Cycle
from Backend.i18n import tr
from Frontend.colors import Colors, selected_item_style
from Frontend.CustomElements.cycleIcon import ICON_SIZE, cycle_icon
from Frontend.CustomElements.indentDelegate import INDENT, LEVEL, IndentDelegate, details_width, set_details

class CyclesListWidget(QListWidget):
    # hotkeys of the actions on a cycle, MainPage binds them to the selected cycle, the right-click menu shows them
    SHORTCUTS = {"up": "Ctrl+Up", "down": "Ctrl+Down", "duplicate": "Ctrl+D", "shift": "Ctrl+T", "rotate": "Ctrl+R",
                 "delete": "Del", "copy": "Ctrl+C", "cut": "Ctrl+X", "paste": "Ctrl+V", "toggle": "Ctrl+E",
                 "into": "Ctrl+Right", "out": "Ctrl+Left", "rename": "F2"}
    MAX_NAME_WIDTH = 220 # px, a longer name of the user is cut off instead of widening the list

    # an action of the right-click menu (a key of SHORTCUTS), with the row clicked (-1: below the last one). MainPage
    # selects the row if it isn't selected and does it like the hotkey, on all selected cycles
    action_requested = Signal(str, int)
    cycles_dropped = Signal(list) # the dragged cycles, at their new place
    repeat_requested = Signal(object, int) # a pattern class to put the cycles into, with the row clicked
    cycle_toggled = Signal(int) # row whose checkbox turned the cycle on or off
    cycleHovered = Signal(int) # row under the mouse, -1 for none

    def __init__(self, handler, library):
        super().__init__()
        self.library = library # for the active tool of each cycle in the error check
        # Enable custom context menu
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_context_menu)
        self.handler = handler
        self.setStyleSheet(f"""
            QListWidget {{ outline: 0; }}
            QListWidget::item {{ padding: 4px; }}
            QListWidget::item:hover {{ background-color: {Colors.background_light}; }}
            QListWidget::item:selected {{ {selected_item_style()} }}
        """)
        self.currentItemChanged.connect(self.mark_current_item)
        self.itemChanged.connect(self.item_changed)
        # several cycles with Ctrl and Shift, the actions of the menu and the hotkeys work on all of them
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        # reorder by drag and drop, Qt draws a line where the cycle will land
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDropIndicatorShown(True)
        self.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.setItemDelegate(IndentDelegate(self)) # the cycles in a pattern are indented
        self._pressed_x = 0 # where a drag started, moving it sideways changes the pattern the cycle lands in
        self.setMouseTracking(True) # the row under the mouse is shown in the views
        self._hovered = -1 # row under the mouse, as last emitted
        self._highlighted = -1 # row highlighted for the cycle under the mouse in a view
        self._error_rows = set()
        self._warning_rows = set()
        self._running = -1 # row the simulation runs

    def mousePressEvent(self, event):
        self._pressed_x = event.position().toPoint().x()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        if not event.buttons():
            self.emit_hovered(self.indexAt(event.position().toPoint()).row())

    def leaveEvent(self, event):
        self.emit_hovered(-1)
        super().leaveEvent(event)

    def emit_hovered(self, row):
        if row != self._hovered:
            self._hovered = row
            self.cycleHovered.emit(row)

    def set_highlighted(self, row):
        # the row of the cycle under the mouse in a view, with the hover color, and scrolled into sight
        if row == self._highlighted:
            return
        previous, self._highlighted = self._highlighted, row
        self.paint_row(previous)
        self.paint_row(row)
        if 0 <= row < self.count() and row != self._hovered:
            self.scrollToItem(self.item(row))

    def set_running(self, row):
        # the cycle the simulation runs in green, -1 for none
        if row == self._running:
            return
        previous, self._running = self._running, row
        self.paint_row(previous)
        self.paint_row(row)
        if 0 <= row < self.count():
            self.scrollToItem(self.item(row))

    def paint_row(self, row):
        item = self.item(row) if 0 <= row < self.count() else None
        if item is None:
            return
        if row == self._highlighted:
            item.setBackground(QColor(Colors.background_light))
        elif row == self._running:
            item.setBackground(QColor(Colors.running))
        else:
            item.setBackground(QColor(Colors.error) if row in self._error_rows else
                               QColor(Colors.warning) if row in self._warning_rows else QBrush())

    def program(self):
        return self.handler.get_active_program()

    def selected_rows(self):
        # sorted rows of the selected cycles, without the first stock, which always stays at the top
        cycles = self.program().program_array
        return sorted(row for row in (self.row(item) for item in self.selectedItems()) if 0 < row < len(cycles))

    def dropEvent(self, event):
        source = self.currentRow()
        pos = event.position().toPoint()
        item = self.itemAt(pos)
        if item is None:
            target = self.count() # below the last cycle
        else:
            # same rule as the drop line: upper half of an item = above it
            target = self.row(item) + (pos.y() > self.visualItemRect(item).center().y())
        # Qt must not move the item itself, the list is rebuilt from the program
        event.ignore()
        rows = self.selected_rows()
        if source not in rows: # dragged without being selected
            if source < 1:
                return
            rows = [source]
        cycles = self.program().program_array
        moved = [cycles[row] for row in rows]
        # below the last cycle of a pattern can be in or after the pattern: the cycle stays as deep as it was, dragged
        # to the right it goes deeper, to the left less deep
        level = cycles[source if source in rows else rows[0]].level + round((pos.x() - self._pressed_x) / (2 * INDENT))
        if self.handler.move_cycles(rows, target, max(level, 0)):
            self.cycles_dropped.emit(moved)

    def item_changed(self, item):
        # the checkbox of a row turns its cycle on or off. Other changes of an item (font, tooltip, color) end here too,
        # they don't change the check state
        row = self.row(item)
        cycles = self.program().program_array
        if not 0 <= row < len(cycles) or cycles[row].starts_operation:
            return
        enabled = item.checkState() == Qt.Checked
        if enabled == cycles[row].enabled:
            return
        self.program().set_enabled([row], enabled)
        blocked = self.blockSignals(True)
        for i, cycle in enumerate(cycles): # a pattern switches the cycles in it, a cycle can turn on its pattern
            if not cycle.starts_operation:
                self.item(i).setCheckState(Qt.Checked if cycle.enabled else Qt.Unchecked)
                self.style_row(i)
        self.blockSignals(blocked)
        self.cycle_toggled.emit(row)

    def style_row(self, row):
        # a turned off cycle in gray italics
        item = self.item(row)
        enabled = self.program().program_array[row].enabled
        blocked = self.blockSignals(True) # also while fill() blocks them
        font = item.font()
        font.setItalic(not enabled)
        item.setFont(font)
        item.setForeground(QBrush() if enabled else QColor(Colors.text_off))
        self.blockSignals(blocked)

    def show_context_menu(self, pos: QPoint):
        item = self.itemAt(pos)
        row = self.row(item)
        keys = self.SHORTCUTS
        cycles = self.program().program_array
        menu = QMenu()
        if item is None or row == 0:
            # the first stock or below the cycles: only paste, below the stock or at the end
            actions = {menu.addAction(f"{tr('Paste')}\t{keys['paste']}"): "paste"}
            action = menu.exec_(self.mapToGlobal(pos))
            if action in actions:
                self.action_requested.emit("paste", row if item is not None else -1)
            return
        # the selected cycles if the clicked one is one of them, else only the clicked one
        rows = self.selected_rows()
        if row not in rows:
            rows = [row]
        chosen = [cycles[r] for r in rows]
        if len(rows) > 1:
            menu.addSection(tr("{count} cycles").format(count=len(rows)))
        entries = [("copy", tr("Copy")), ("cut", tr("Cut")), ("paste", tr("Paste below")), None,
                   ("toggle", tr("Turn off") if any(cycle.enabled for cycle in chosen) else tr("Turn on")),
                   ("up", tr("Move up")), ("down", tr("Move down")), ("duplicate", tr("Duplicate"))]
        if all(cycle.starts_operation for cycle in chosen):
            entries = [entry for entry in entries if entry is None or entry[0] != "toggle"]
        if len(rows) == 1:
            entries.insert(4, ("rename", tr("Rename")))
        if not all(cycle.starts_operation for cycle in chosen):
            entries.append(("into", tr("Into Pattern above")))
        if any(cycle.level > 0 for cycle in chosen):
            entries.append(("out", tr("Out of Pattern")))
        # e.g. tool change or custom G-code have no position, hide the entries
        heads = self.program().heads(rows)
        if any(self.handler.movable(head) for head in heads):
            entries.append(("shift", tr("Shift Position")))
        if any(self.handler.rotatable(head) for head in heads):
            entries.append(("rotate", tr("Rotate")))
        entries.append(("delete", tr("Delete")))
        actions = {}
        for entry in entries:
            if entry is None:
                menu.addSeparator()
            else:
                actions[menu.addAction(f"{entry[1]}\t{keys[entry[0]]}")] = entry[0]
        repeats = {}
        if self.handler.can_repeat(rows):
            menu.addSeparator()
            submenu = menu.addMenu(tr("Repeat with Pattern"))
            for pattern in Cycle.__subclasses__():
                if pattern.pattern:
                    icon = cycle_icon(pattern(), pixel_ratio=self.devicePixelRatioF())
                    repeats[submenu.addAction(icon, pattern.name)] = pattern
        action = menu.exec_(self.mapToGlobal(pos))
        if action in actions:
            self.action_requested.emit(actions[action], row)
        elif action in repeats:
            self.repeat_requested.emit(repeats[action], row)

    def mark_current_item(self, current, previous):
        # bold text for the selected cycle (font-weight isn't reliable in item stylesheets)
        for item, bold in ((previous, False), (current, True)):
            if item is not None:
                font = item.font()
                font.setBold(bold)
                item.setFont(font)

    def fitting_width(self):
        # width that shows the longest entry completely (a name of the user up to MAX_NAME_WIDTH): bold like the selected
        # one, the icon with its gap, the item padding (4 px each side), the frame and a vertical scroll bar
        font = QFont(self.font())
        font.setBold(True)
        metrics = QFontMetrics(font)
        text = 0
        for item, cycle in zip(map(self.item, range(self.count())), self.program().program_array):
            name, details = metrics.horizontalAdvance(item.text()), details_width(self.font(), item)
            if cycle.title:
                name, details = min(name, self.MAX_NAME_WIDTH), min(details, self.MAX_NAME_WIDTH)
            text = max(text, max(name, details) + INDENT * item.data(LEVEL))
        checkbox = self.style().pixelMetric(QStyle.PM_IndicatorWidth) + 8
        return (text + checkbox + self.iconSize().width() + 6 + 2 * 4 + 2 * self.frameWidth()
                + self.verticalScrollBar().sizeHint().width() + 4)

    def update(self):
        # without signals: a checkable item reads as unchecked until its state is set, item_changed would turn it off
        self.blockSignals(True)
        self.fill()
        self.blockSignals(False)
        self.mark_errors()

    def update_details(self):
        # the second lines: positions and times
        blocked = self.blockSignals(True)
        for row in range(self.count()):
            set_details(self.item(row), self.program(), row)
        self.blockSignals(blocked)
        self.scheduleDelayedItemsLayout() # a row without a second line is lower

    def fill(self):
        self.clear()
        active_program = self.handler.get_active_program()
        for i, cycle in enumerate(active_program.program_array):
            self.addItem(active_program.label(i))
            item = self.item(i)
            item.setData(LEVEL, cycle.level)
            set_details(item, active_program, i)
            item.setIcon(cycle_icon(cycle, pixel_ratio=self.devicePixelRatioF()))
            if i == 0:
                item.setFlags(item.flags() & ~Qt.ItemIsDragEnabled)
            if not cycle.starts_operation:
                # the checkbox turns the cycle on or off
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked if cycle.enabled else Qt.Unchecked)
                self.style_row(i)

    def mark_errors(self):
        # cycles the machine would refuse get a red background, those that mill into an imported part an orange one. The
        # tooltip has the reasons
        program = self.handler.get_active_program()
        self._error_rows, self._warning_rows = set(), set()
        for i in range(self.count()):
            errors = program.errors(i, self.library)
            if errors:
                self._error_rows.add(i)
            if program.program_array[i].enabled:
                # without errors what kind of cycle it is, if its name doesn't say it
                cycle = program.program_array[i]
                texts = [error.text for error in errors]
                if cycle.part_warning:
                    self._warning_rows.add(i)
                    texts.append(cycle.part_warning)
                self.item(i).setToolTip("\n".join(texts) or (cycle.name if cycle.title else ""))
            else:
                self.item(i).setToolTip(tr("Turned off: the machine skips it. Tick it to turn it on."))
            self.paint_row(i)

