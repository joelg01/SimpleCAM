from PySide6.QtCore import Qt, QPoint, QSize, Signal
from PySide6.QtGui import QColor, QBrush, QFont, QFontMetrics
from PySide6.QtWidgets import QMenu, QListWidget, QAbstractItemView

from Frontend.colors import Colors
from Frontend.CustomElements.cycleIcon import ICON_SIZE, cycle_icon

class CyclesListWidget(QListWidget):
    # hotkeys of the actions on a cycle, MainPage binds them to the selected cycle, the right-click menu shows them
    SHORTCUTS = {"up": "Ctrl+Up", "down": "Ctrl+Down", "duplicate": "Ctrl+D", "shift": "Ctrl+T", "rotate": "Ctrl+R",
                 "delete": "Del", "copy": "Ctrl+C", "cut": "Ctrl+X", "paste": "Ctrl+V"}

    # "copy", "cut" or "paste" from the right-click menu, with the row clicked (-1: below the last one). MainPage
    # selects the row and does it like the hotkey
    clipboard_requested = Signal(str, int)
    cycle_deleted = Signal()
    cycle_moved = Signal()
    cycle_shifted = Signal()
    cycle_dropped = Signal(int) # new index of the dragged cycle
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
            QListWidget::item:selected {{ background-color: {Colors.background_label}; color: white; }}
        """)
        self.currentItemChanged.connect(self.mark_current_item)
        # reorder by drag and drop, Qt draws a line where the cycle will land
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDropIndicatorShown(True)
        self.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.setMouseTracking(True) # the row under the mouse is shown in the views
        self._hovered = -1 # row under the mouse, as last emitted
        self._highlighted = -1 # row highlighted for the cycle under the mouse in a view
        self._error_rows = set()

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

    def paint_row(self, row):
        item = self.item(row) if 0 <= row < self.count() else None
        if item is None:
            return
        if row == self._highlighted:
            item.setBackground(QColor(Colors.background_light))
        else:
            item.setBackground(QColor(Colors.error) if row in self._error_rows else QBrush())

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
        if source < 0:
            return
        index = self.handler.move_cycle(source, target)
        self.cycle_dropped.emit(index)

    def show_context_menu(self, pos: QPoint):
        # Get the item at the click position
        item = self.itemAt(pos)
        row = self.row(item)
        keys = self.SHORTCUTS
        if item is None or self.handler.get_active_program().program_array[row].pinned:
            # the stock or below the cycles: only paste, below the stock or at the end
            menu = QMenu()
            action_paste = menu.addAction(f"Paste\t{keys['paste']}")
            if menu.exec_(self.mapToGlobal(pos)) == action_paste:
                self.clipboard_requested.emit("paste", row if item is not None else -1)
            return
        menu = QMenu()
        action_copy = menu.addAction(f"Copy\t{keys['copy']}")
        action_cut = menu.addAction(f"Cut\t{keys['cut']}")
        action_paste = menu.addAction(f"Paste below\t{keys['paste']}")
        menu.addSeparator()
        action_move_up = menu.addAction(f"Move up\t{keys['up']}")
        action_move_down = menu.addAction(f"Move down\t{keys['down']}")
        action_duplicate = menu.addAction(f"Duplicate\t{keys['duplicate']}")
        action_shift_position = menu.addAction(f"Shift Position\t{keys['shift']}")
        action_rotate = menu.addAction(f"Rotate\t{keys['rotate']}")
        # e.g. tool change or custom G-code have no position, hide the entries
        cycle = self.handler.get_active_program().program_array[row]
        action_shift_position.setVisible(cycle.movable())
        action_rotate.setVisible(cycle.movable() and cycle.rotatable())
        action_delete = menu.addAction(f"Delete\t{keys['delete']}")
        action = menu.exec_(self.mapToGlobal(pos))
        for clipboard_action, name in ((action_copy, "copy"), (action_cut, "cut"), (action_paste, "paste")):
            if action == clipboard_action:
                self.clipboard_requested.emit(name, row)
        if action == action_move_up:
            self.handler.move_cycle_up(row)
            self.update()
            self.cycle_moved.emit()
        if action == action_move_down:
            self.handler.move_cycle_down(row)
            self.update()
            self.cycle_moved.emit()
        if action == action_duplicate:
            self.handler.duplicate_cycle(row)
            self.update()
            self.cycle_moved.emit()
        if action == action_shift_position:
            shift_values = self.handler.show_shift_menu()
            self.handler.shift_cycle(row, shift_values)
            self.cycle_shifted.emit()
        if action == action_rotate:
            rotate_values = self.handler.show_rotate_menu()
            self.handler.rotate_cycle(row, rotate_values)
            self.cycle_shifted.emit()
        if action == action_delete:
            self.handler.delete_cycle(row)
            self.update()
            self.cycle_deleted.emit()


    def mark_current_item(self, current, previous):
        # bold text for the selected cycle (font-weight isn't reliable in item stylesheets)
        for item, bold in ((previous, False), (current, True)):
            if item is not None:
                font = item.font()
                font.setBold(bold)
                item.setFont(font)

    def fitting_width(self):
        # width that shows the longest entry completely: bold like the selected one, the icon with its gap, the item
        # padding (4 px each side), the frame and a vertical scroll bar
        font = QFont(self.font())
        font.setBold(True)
        metrics = QFontMetrics(font)
        text = max((metrics.horizontalAdvance(self.item(i).text()) for i in range(self.count())), default=0)
        return (text + self.iconSize().width() + 6 + 2 * 4 + 2 * self.frameWidth()
                + self.verticalScrollBar().sizeHint().width() + 4)

    def update(self):
        self.clear()
        active_program = self.handler.get_active_program()
        for i in range(len(active_program.program_array)):
            self.addItem(active_program.label(i))
            self.item(i).setIcon(cycle_icon(active_program.program_array[i], pixel_ratio=self.devicePixelRatioF()))
            if active_program.program_array[i].pinned:
                self.item(i).setFlags(self.item(i).flags() & ~Qt.ItemIsDragEnabled)
        self.mark_errors()

    def mark_errors(self):
        # cycles the machine would refuse get a red background, the tooltip lists the errors
        program = self.handler.get_active_program()
        self._error_rows = set()
        for i in range(self.count()):
            errors = program.errors(i, self.library)
            if errors:
                self._error_rows.add(i)
            self.item(i).setToolTip("\n".join(error.text for error in errors))
            self.paint_row(i)

