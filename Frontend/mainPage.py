import json
import os
import time
from functools import partial

from PySide6.QtCore import QMimeData, QSize, QTimer
from PySide6.QtGui import QCursor, QKeySequence, QShortcut, Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QListWidget, QListWidgetItem, QFileDialog, QMenu, \
    QMessageBox, QSizePolicy, QListView, QApplication, QPushButton

from Backend.cycle import Cycle
from Backend.contours import UNDERCUT, ContourSelection
from Backend.Cycles.cycleDxfDrawing import CycleDxfDrawing
from Backend.dxfDrawing import DxfError
from Backend.i18n import tr
from Backend.partCheck import Parts
from Backend.profilePath import PathError
from Backend.program import EXTENSION, Program
from Backend.expression import evaluate
import Backend.Cycles # registers all cycle classes
from Frontend.CustomElements.cycleIcon import cycle_icon
from Frontend.CustomElements.cyclesListWidget import CyclesListWidget
from Frontend.CustomElements.bottomBar import ActionBar
from Frontend.CustomElements.hintBar import HintBar
from Frontend.CustomElements.panelRow import panel_row
from Frontend.CustomElements.valueDialog import ValueDialog
from Frontend.CustomElements.visualizationPanel import VisualizationPanel

from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget, ParameterItemWidget, \
    ParameterToolWidget, ParameterCheckboxWidget, ParameterTextWidget, ParameterMaterialWidget, \
    ParameterChoiceWidget
from Frontend.CustomElements.pushButton import PushButton
from Frontend import appSettings
from Frontend.colors import Colors
from Frontend.cycleTimes import CycleTimes
from Frontend.exportDialog import ExportDialog
from Frontend.mainPageHandler import MainPageHandler
from Frontend.recentPrograms import add_recent_program, menu_labels, recent_programs, settings
from Frontend.CustomElements.userLabels import UserBigLabel


UNDERCUT_LEFT = 0.2 # mm between a cutter and the edge under the material from which it is told
ADD_CYCLE_KEY = "Ctrl+Shift+A"
ADD_OTHER_KEY = "Ctrl+Shift+O"
SHIFT_ALL_KEY = "Ctrl+Shift+T"
ROTATE_ALL_KEY = "Ctrl+Shift+R"
SAVE_KEY = "Ctrl+S"
LOAD_KEY = "Ctrl+O"
NEW_KEY = "Ctrl+N"
EXPORT_KEY = "Ctrl+E"
UNDO_KEY = "Ctrl+Z"
REDO_KEY = "Ctrl+Y"
SAVED_MESSAGE_MS = 3000 # how long the hint bar confirms a save
CLIPBOARD_FORMAT = "application/x-simplecam-cycles" # copied cycles as JSON, besides their G-code as plain text
DRAWING_FOLDER_KEY = "drawing_folder" # setting: where the last drawing was loaded from
EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Examples", "DXF") # drawings to try
PROGRAM_FILTER = tr("SimpleCAM Programs (*{extension});;All Files (*)").format(extension=EXTENSION)


class MainPage(QWidget):
    CYCLES_MIN_WIDTH = 150 # px, the cycle list grows for longer names

    def __init__(self, library, machine_model = None):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.handler = MainPageHandler()
        self.handler.machine_model = machine_model
        self.library = library # shared with the tools page
        self.cycle_times = CycleTimes(library) # for the cycle list, also that of the machine page
        self.name_input = None # the input of the name of the selected cycle, None for the stock

        ################################################################################################################
        ############################### Top Bar
        ################################################################################################################
        # hint bar: explains the selected cycle or parameter
        top_bar_widget = HintBar()
        self.hint_label = top_bar_widget
        self.hint_key = None # parameter whose hint is shown, None for the cycle description
        self.parameter_widgets = {} # key: parameter widget of the selected cycle

        ################################################################################################################
        ############################### Middle (main part)
        ################################################################################################################
        # Cycles Box
        cycles_widget = UserInteractWidget() # at least as wide as its longest name, fit_cycles_width()
        self.cycles_widget = cycles_widget
        self.cycles_list = CyclesListWidget(handler=self.handler, library=self.library)
        cycles_box = QVBoxLayout(cycles_widget)
        cycles_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.program_label = UserBigLabel(tr("Program"))
        cycles_box.addWidget(self.program_label)
        cycles_box.addWidget(self.cycles_list)

        # Parameters Box
        param_widget = UserNoInteractWidget()
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.param_label = UserBigLabel(tr("Parameters"))
        param_box.addWidget(self.param_label)
        self.param_list = QListWidget()
        self.param_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff) # the rows fit its width
        # lay the rows out again when the list gets its size: the first program is loaded before the window is shown,
        # then the rows would keep the default width and push the inputs out of view
        self.param_list.setResizeMode(QListView.Adjust)
        param_box.addWidget(self.param_list)

        # Visualization Box
        self.visualization = VisualizationPanel(self.handler, self.library, machine_model=machine_model)
        visu_widget = self.visualization
        self.xy_visualization, self.xz_visualization = self.visualization.views_2d()

        # the three boxes side by side, their widths can be dragged
        middle_widget, _ = panel_row([(cycles_widget, self.CYCLES_MIN_WIDTH, self.CYCLES_MIN_WIDTH),
                                      (param_widget, 240, 200), (visu_widget, None, 300)])

        ################################################################################################################
        ############################### Actions in the bottom bar of the window
        ################################################################################################################
        self.add_cycle_button = PushButton(tr("Add Cycle"))
        self.add_other_button = PushButton(tr("Add Other"))
        self.modify_program_button = PushButton(tr("Modify Program"))
        self.save_program_button = PushButton(tr("Save"))
        self.load_program_button = PushButton(tr("Load"))
        self.create_program_button = PushButton(tr("New"))
        self.export_button = PushButton(tr("Export"))
        self.actions = ActionBar([self.add_cycle_button, self.add_other_button, self.modify_program_button,
                                  self.save_program_button, self.load_program_button, self.create_program_button,
                                  self.export_button])

        ################################################################################################################
        ############################### Combine into a main vertical layout
        ################################################################################################################
        main_layout = QVBoxLayout()
        main_layout.addWidget(top_bar_widget)
        main_layout.addWidget(middle_widget)

        # Apply layout to the widget
        self.setLayout(main_layout)

        for button, key in ((self.add_cycle_button, ADD_CYCLE_KEY), (self.add_other_button, ADD_OTHER_KEY),
                            (self.save_program_button, SAVE_KEY), (self.load_program_button, LOAD_KEY),
                            (self.create_program_button, NEW_KEY), (self.export_button, EXPORT_KEY)):
            button.setToolTip(key)

        # Connect Buttons
        self.cycles_list.itemClicked.connect(self.cycle_selected_clicked)

        self.add_cycle_button.clicked.connect(self.add_button_clicked)
        self.add_other_button.clicked.connect(self.add_other_clicked)
        self.modify_program_button.clicked.connect(self.modify_program_clicked)
        self.save_program_button.clicked.connect(self.save_program_clicked)
        self.load_program_button.clicked.connect(self.load_program_clicked)
        self.create_program_button.clicked.connect(self.create_program_clicked)
        self.export_button.clicked.connect(self.export_clicked)

        # Connect Signals
        self.cycle_times.changed.connect(self.update_cycle_details)
        self.cycle_times.warningsChanged.connect(self.show_warnings)
        self.cycles_list.action_requested.connect(self.list_action_requested)
        self.cycles_list.repeat_requested.connect(self.repeat_requested)
        self.cycles_list.cycles_dropped.connect(self.select_cycles) # keeps the dragged cycles selected
        self.cycles_list.cycle_toggled.connect(self.cycle_toggled)
        self.xy_visualization.cycleClicked.connect(self.load_all)
        self.xz_visualization.cycleClicked.connect(self.load_all)
        # the cycle under the mouse in the list or a 2D view is highlighted in all of them and in the 3D view
        for source in (self.cycles_list, self.xy_visualization, self.xz_visualization):
            source.cycleHovered.connect(self.set_hovered_cycle)
        for view in (self.xy_visualization, self.xz_visualization):
            view.elementClicked.connect(self.element_clicked)
        self.visualization.view_3d.elementClicked.connect(self.element_clicked)
        self.visualization.view_3d.sideClicked.connect(self.side_clicked)
        self.visualization.view_3d.sideProblem.connect(self.side_failed)
        self.visualization.contour_bar.createRequested.connect(self.create_from_contours)
        self.visualization.contour_bar.equalRequested.connect(self.choose_equal_holes)
        self.visualization.contour_bar.replaceRequested.connect(self.replace_drawing)
        self.visualization.contour_bar.singleLinesChanged.connect(self.set_single_lines)
        self.visualization.cycleSimulated.connect(self.cycles_list.set_running)
        for view in (self.xy_visualization, self.xz_visualization):
            view.pointDragStarted.connect(self.point_drag_started)
            view.pointDragged.connect(self.point_dragged)
            view.pointDragFinished.connect(self.record_change) # the whole drag is one undo step
            view.pointDragCancelled.connect(self.point_drag_cancelled)
        self.drag_start_values = {} # parameter values of the points when a drag in the view started
        self.add_shortcuts()
        self.pick_key = None # the parameter that gets a contour of a drawing while handler.pick_rows is set
        self.pick_selection = None # the elements clicked for it
        self.pick_cancel = QShortcut(QKeySequence(Qt.Key_Escape), self)
        self.pick_cancel.setEnabled(False) # Escape also cancels a drag in the views
        self.pick_cancel.activated.connect(self.stop_picking)
        self.saved_timer = QTimer(self) # a new save starts it again
        self.saved_timer.setSingleShot(True)
        self.saved_timer.setInterval(SAVED_MESSAGE_MS)
        self.saved_timer.timeout.connect(self.restore_hint)
        # Load Page
        self.load_all()

    ################################################################################################################
    ############################### Actions
    ################################################################################################################

    def add_shortcuts(self):
        # a parameter input keeps its editing keys like Del, QLineEdit claims them before the shortcut. Only the page
        # that is shown reacts, a shortcut of a hidden widget is off
        keys = CyclesListWidget.SHORTCUTS
        for key, action, repeat in ((keys["up"], partial(self.move_selected, True), True),
                                    (keys["down"], partial(self.move_selected, False), True),
                                    (keys["duplicate"], self.duplicate_selected, False),
                                    (keys["shift"], self.shift_selected, False),
                                    (keys["rotate"], self.rotate_selected, False),
                                    (keys["delete"], self.delete_selected, False),
                                    (keys["copy"], self.copy_selected, False),
                                    (keys["cut"], self.cut_selected, False),
                                    (keys["paste"], self.paste_cycles, False),
                                    (keys["toggle"], self.toggle_selected, False),
                                    (keys["into"], self.move_into_pattern, False),
                                    (keys["out"], self.move_out_of_pattern, False),
                                    (keys["rename"], self.rename_selected, False),
                                    (ADD_CYCLE_KEY, self.add_button_clicked, False),
                                    (ADD_OTHER_KEY, self.add_other_clicked, False),
                                    (SHIFT_ALL_KEY, self.shift_all_cycles, False),
                                    (ROTATE_ALL_KEY, self.rotate_all_cycles, False),
                                    (SAVE_KEY, self.save_program_clicked, False),
                                    (LOAD_KEY, self.browse_program, False),
                                    (NEW_KEY, self.create_program_clicked, False),
                                    (EXPORT_KEY, self.export_clicked, False),
                                    (UNDO_KEY, self.undo, True),
                                    (REDO_KEY, self.redo, True),
                                    ("Ctrl+Shift+Z", self.redo, True)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(repeat) # holding a key must not delete or duplicate a whole row of cycles
            shortcut.activated.connect(action)

    def selected_rows(self):
        # sorted rows of the selected cycles a cycle action works on: those selected in the list (without the first
        # stock), else the active cycle, empty if that is the first stock or there is none
        rows = self.cycles_list.selected_rows()
        if rows:
            return rows
        row = self.handler.active_cycle_index
        cycles = self.handler.active_program.program_array
        return [row] if 0 < row < len(cycles) else []

    def selected_cycles(self):
        cycles = self.handler.active_program.program_array
        return [cycles[row] for row in self.selected_rows()]

    def select_cycles(self, chosen, active = None):
        # selects the cycles (objects, they keep their identity when rows move), active shows its parameters
        # (else the last one of them)
        cycles = self.handler.active_program.program_array
        ids = {id(cycle) for cycle in chosen}
        rows = [row for row, cycle in enumerate(cycles) if id(cycle) in ids]
        active = self.handler.active_cycle if active is None else active
        active_row = next((row for row, cycle in enumerate(cycles) if cycle is active and row in rows),
                          rows[-1] if rows else len(cycles) - 1)
        self.load_all(active_row, rows)

    def move_selected(self, up):
        chosen = self.selected_cycles()
        if self.handler.move_cycles_by(self.selected_rows(), -1 if up else 1):
            self.select_cycles(chosen)

    def duplicate_selected(self):
        rows = self.handler.active_program.block_rows(self.selected_rows())
        if not rows:
            return
        copies = self.handler.duplicate_cycles(rows)
        # the copy of the active cycle shows its parameters, so that it can be edited right away
        active = rows.index(self.handler.active_cycle_index) if self.handler.active_cycle_index in rows else -1
        self.select_cycles(copies, copies[active])

    def shift_selected(self):
        rows, chosen = self.selected_rows(), self.selected_cycles()
        if any(self.handler.movable(row) for row in rows):
            self.handler.shift_cycles(rows, self.handler.show_shift_menu())
            self.select_cycles(chosen)

    def rotate_selected(self):
        # each cycle around the zero, or with "Rotate around Start" around its own start
        rows, chosen = self.selected_rows(), self.selected_cycles()
        if any(self.handler.rotatable(row) for row in self.handler.active_program.heads(rows)):
            self.handler.rotate_cycles(rows, *self.handler.show_rotate_menu())
            self.select_cycles(chosen)

    def move_into_pattern(self):
        chosen = self.selected_cycles()
        if self.handler.move_into_pattern(self.selected_rows()):
            self.select_cycles(chosen)
        elif chosen:
            self.show_problem(tr("There is no pattern right above the cycle."))

    def move_out_of_pattern(self):
        chosen = self.selected_cycles()
        if self.handler.move_out_of_pattern(self.selected_rows()):
            self.select_cycles(chosen)

    def repeat_requested(self, pattern_class, row):
        # from the right-click menu, like list_action_requested
        if row not in self.cycles_list.selected_rows():
            self.load_all(row)
        self.repeat_selected(pattern_class)

    def repeat_selected(self, pattern_class):
        # the selected cycles into a new pattern, which gets selected to set its parameters
        rows = self.selected_rows()
        if self.handler.can_repeat(rows):
            self.select_cycles([self.handler.repeat_cycles(rows, pattern_class)])

    def show_problem(self, text):
        # why an action does nothing, in the hint bar for a moment
        self.hint_label.setText("", text)
        self.saved_timer.start()

    def toggle_selected(self):
        # turns the selected cycles off, or on if all of them are off
        chosen = self.selected_cycles()
        cycles = [cycle for cycle in chosen if not cycle.starts_operation] # a stock can't be turned off
        if cycles:
            enabled = not any(cycle.enabled for cycle in cycles)
            self.handler.active_program.set_enabled(self.selected_rows(), enabled)
            self.select_cycles(chosen)

    def cycle_toggled(self, row):
        # a checkbox in the list: the following cycles can get another tool or rotary position, so errors and views change
        self.cycles_list.mark_errors()
        self.update_visualization()
        if self.hint_key is not None:
            self.show_parameter_hint(self.hint_key)
        elif 0 <= self.handler.active_cycle_index < self.cycles_list.count():
            self.show_cycle_hint()
        self.record_change()

    def list_action_requested(self, action, row):
        # from the right-click menu: the clicked row (-1: the last one) is selected unless it is one of the selected
        # cycles, then like the hotkey
        if row < 0:
            row = self.cycles_list.count() - 1
        if row not in self.cycles_list.selected_rows():
            self.load_all(row)
        {"copy": self.copy_selected, "cut": self.cut_selected, "paste": self.paste_cycles,
         "toggle": self.toggle_selected, "up": partial(self.move_selected, True),
         "down": partial(self.move_selected, False), "duplicate": self.duplicate_selected,
         "shift": self.shift_selected, "rotate": self.rotate_selected, "delete": self.delete_selected,
         "into": self.move_into_pattern, "out": self.move_out_of_pattern, "rename": self.rename_selected}[action]()

    def rename_selected(self):
        # its name is the first input of the parameters
        if self.name_input is not None:
            self.param_list.scrollToTop()
            self.name_input.setFocus()
            self.name_input.selectAll()

    def name_changed(self, text):
        self.handler.active_cycle.title = text.strip()
        self.show_active_label()
        self.cycles_list.mark_errors() # the tooltip has the kind of a named cycle
        self.update_cycle_details()
        self.record_change((self.handler.active_cycle_index, "title")) # typing is one undo step

    def show_name_hint(self):
        self.show_hint(tr("**Name:** your own name for the cycle in the list, e.g. what it mills. It is saved in the program "
                          "and changes nothing on the machine. Empty: the list shows the kind of the cycle."))

    def copy_selected(self):
        # the cycles as in a program file (JSON) in the own format, which paste reads, also in another program.
        # As plain text their G-code lines, e.g. for an editor
        chosen = self.selected_cycles()
        if not chosen:
            return False
        copies = self.handler.active_program.extract(self.selected_rows()) # a pattern with the cycles in it
        data = QMimeData()
        data.setText("\n".join(cycle.create_gcode() for cycle in copies))
        data.setData(CLIPBOARD_FORMAT, json.dumps(Program.cycles_data(copies)).encode("utf-8"))
        QApplication.clipboard().setMimeData(data)
        what = (self.active_label() if len(chosen) == 1 and chosen[0] is self.handler.active_cycle
                else tr("{count} cycles").format(count=len(chosen)))
        self.hint_label.show_success(tr("✓  Copied {what}. Paste with {key} below the selected cycle, also in another "
                                        "program.").format(what=what, key=CyclesListWidget.SHORTCUTS['paste']))
        self.saved_timer.start()
        return True

    def cut_selected(self):
        if self.copy_selected():
            self.delete_selected()

    def paste_cycles(self):
        # the cycles copied in the list (also of another program) below the selected one
        data = QApplication.clipboard().mimeData()
        cycles = []
        if data.hasFormat(CLIPBOARD_FORMAT):
            try:
                cycles = Program.cycles_from_data(json.loads(bytes(data.data(CLIPBOARD_FORMAT)).decode("utf-8")))
            except (ValueError, TypeError, AttributeError):
                cycles = []
        if not cycles:
            self.show_problem(tr("Paste: the clipboard holds no cycles. Copy a cycle in the list first "
                                 "({key}).").format(key=CyclesListWidget.SHORTCUTS['copy']))
            return
        last = self.handler.insert_cycles(cycles)
        self.load_all(last, list(range(last - len(cycles) + 1, last + 1))) # the pasted cycles selected

    def delete_selected(self):
        rows = self.selected_rows()
        if rows:
            self.handler.delete_cycles(rows)
            # the cycle that moved up into the first deleted row, not the last one
            self.load_all(min(rows[0], len(self.handler.active_program.program_array) - 1))

    def load_all(self, cycle_index = 9999, selection = None):
        # rebuilds the page with cycle_index active (its parameters shown) and the rows of selection selected with it
        self.handler.pick_rows = None
        self.pick_cancel.setEnabled(False)
        self.cycles_list.update()
        self.fit_cycles_width()
        if cycle_index == 9999:
            # the last one, but not inside a pattern: a new cycle then goes below the pattern
            cycle_index = self.handler.active_program.last_head()
        if self.cycles_list.count() > cycle_index and cycle_index >= 0:
            self.handler.set_active_cycle(cycle_index)
            self.cycles_list.setCurrentRow(cycle_index)
            rows = {row for row in (selection or []) if 0 <= row < self.cycles_list.count()} | {cycle_index}
            for row in rows:
                self.cycles_list.item(row).setSelected(True)
            self.handler.selected_indices = rows
            self.update_params_list(self.handler.active_cycle)
        else:
            self.handler.selected_indices = set()
            self.param_list.clear()
            self.name_input = None
            self.param_label.setText(tr("Parameters"))
            self.show_hint(tr("Add a cycle with \"Add Cycle\" or load a program. Select a cycle to see what it does, "
                              "click into a parameter for an explanation."))
        self.update_visualization()
        self.record_change()

    def record_change(self, merge_key = None):
        # a new undo step if the action changed the program, and the mark of unsaved changes
        self.handler.record_change(merge_key)
        self.show_program_name()

    def show_program_name(self):
        # "*" while the program has changes that aren't saved
        name = self.handler.active_program.name + (" *" if self.handler.modified() else "")
        self.program_label.setText(name)
        self.window().setWindowTitle(f"SimpleCAM - {name}")

    def undo(self):
        self.restore(self.handler.undo())

    def redo(self):
        self.restore(self.handler.redo())

    def restore(self, index):
        if index is not None:
            self.load_all(index)

    def fit_cycles_width(self):
        # the cycle list at least as wide as its longest name, so that no name is cut off
        self.cycles_widget.setMinimumWidth(max(self.CYCLES_MIN_WIDTH, self.cycles_list.fitting_width()))

    def update_visualization(self):
        # after every change of the program
        self.visualization.refresh()
        self.update_cycle_details()
        self.cycle_times.update(self.handler.active_program)

    def update_cycle_details(self):
        self.cycles_list.update_details()
        self.fit_cycles_width()

    def show_warnings(self):
        # other cycles mill into an imported part than before
        self.cycles_list.mark_errors()
        if self.hint_key is None and self.handler.pick_rows is None and not self.saved_timer.isActive():
            self.show_cycle_hint()

    def set_hovered_cycle(self, index):
        # -1 for none. The stock isn't highlighted, it is the whole block
        cycles = self.handler.active_program.program_array
        if 0 <= index < len(cycles) and cycles[index].starts_operation:
            index = -1
        self.cycles_list.set_highlighted(index)
        self.visualization.set_highlighted(index)

    def add_button_clicked(self):
        self.show_add_menu(other=False)

    def add_other_clicked(self):
        self.show_add_menu(other=True)

    def show_add_menu(self, other):
        # "Add Cycle" lists the machining cycles, "Add Other" the cycles with Cycle.other set (tool change, G-code)
        # each entry with the icon of the cycle list
        menu = QMenu()
        action_map = {}
        repeat_map = {}
        ratio = self.devicePixelRatioF()
        for subclass in Cycle.__subclasses__():
            if subclass.other != other:
                continue
            if subclass.pattern:
                # a pattern repeats other cycles: the selected ones, or a new one chosen in the submenu
                submenu = menu.addMenu(cycle_icon(subclass(), pixel_ratio=ratio), subclass.name)
                if self.handler.can_repeat(self.selected_rows()):
                    repeat_map[submenu.addAction(tr("Repeat the selected Cycles"))] = subclass
                    submenu.addSeparator()
                for inner in subclass.inner_classes():
                    action = submenu.addAction(cycle_icon(inner(), pixel_ratio=ratio), inner.name)
                    action_map[action] = subclass, partial(self.new_pattern, subclass, inner)
                continue
            name, create_cycle = subclass.name, subclass
            if subclass.starts_operation:
                name, create_cycle = tr("Stock (new Operation)"), self.handler.new_stock
            action_map[menu.addAction(cycle_icon(subclass(), pixel_ratio=ratio), name)] = subclass, create_cycle
        selected_action = menu.exec(QCursor.pos())
        if selected_action in repeat_map:
            self.repeat_selected(repeat_map[selected_action])
        elif selected_action:
            subclass, create_cycle = action_map[selected_action]
            if subclass.tool_params and not self.library.tools:
                QMessageBox.information(self, subclass.name, tr("There are no tools yet. "
                                                                "Define a tool first with \"Prepare\"."))
                return
            if subclass.file_types is not None:
                cycle = self.load_drawing(subclass.from_file, subclass.file_types)
                if cycle is None:
                    return
                create_cycle = lambda: cycle
            self.handler.add_cycle(create_cycle)
            for key in subclass.tool_params:
                # only existing tools: start with the first tool if the default number doesn't exist
                if self.library.get(int(self.handler.active_cycle.params[key][1])) is None:
                    self.handler.update_parameter(key, self.library.tools[0].number)
            self.load_all(self.handler.active_cycle_index)

    ############################### drawings

    def load_drawing(self, load, file_types, name = ""):
        # asks for a file and loads it with load(path), returns its result. None if cancelled or not readable
        # the first time in the examples
        folder = settings().value(DRAWING_FOLDER_KEY, EXAMPLES if os.path.isdir(EXAMPLES) else os.path.expanduser("~"))
        file_path, _ = QFileDialog.getOpenFileName(self, tr("Open Drawing or Part"), os.path.join(folder, name), file_types)
        if not file_path:
            return None
        try:
            result = load(file_path)
        except (DxfError, OSError) as error:
            QMessageBox.critical(self, tr("Import Geometry"), tr("Failed to read {file}:\n{error}").format(
                file=os.path.basename(file_path), error=error))
            return None
        settings().setValue(DRAWING_FOLDER_KEY, os.path.dirname(file_path))
        return result

    def replace_drawing(self):
        # another file into the selected drawing, its place and hidden layers stay
        cycle = self.handler.active_cycle
        if self.load_drawing(lambda path: cycle.load_file(path) or cycle, cycle.file_types, cycle.file_name) is not None:
            self.load_all(self.handler.active_cycle_index)

    def set_single_lines(self, single):
        self.handler.single_lines = single

    def element_clicked(self, row, element, add, single):
        # an element of a drawing in a view: chooses its contour, and selects the drawing if it isn't
        if self.handler.pick_rows is not None:
            self.pick_contour(row, element, add, single)
            return
        if row != self.handler.active_cycle_index:
            self.load_all(row)
        if self.handler.contour_selection().frame is not None:
            self.handler.contours = None # of a side, this one is seen from above again
        self.handler.contour_selection().click(element, add, single)
        self.visualization.refresh_2d()

    def choose_equal_holes(self):
        self.handler.contour_selection().add_equal_circles()
        self.visualization.refresh_2d()

    def side_clicked(self, side, element, add, single):
        # an element on a side of the selected import in the 3D view: only contours of one side can be chosen together
        chosen = self.handler.contour_selection()
        if not (add and side.same_side(chosen)):
            self.handler.contours = chosen = side
        chosen.click(element, add, single)
        self.visualization.refresh_2d()

    def side_failed(self, text, add):
        # a click on a side the machine can't turn to the tool
        if not add:
            self.handler.contours = None
            self.visualization.refresh_2d()
        self.show_problem(text)

    def pick_clicked(self, key, checked):
        # the button of a path: the next click on a contour in the views copies it into the path, again: cancels
        if not checked:
            self.stop_picking()
            return
        self.pick_key, self.pick_selection = key, None
        rows = self.handler.drawings_in_plane()
        if not rows:
            # no drawing it could be from: a new one above the cycle, in the same plane
            drawing = self.load_drawing(CycleDxfDrawing.from_file, CycleDxfDrawing.file_types)
            if drawing is None:
                self.stop_picking()
                return
            row = self.handler.active_cycle_index
            drawing.level = self.handler.active_cycle.level
            self.handler.active_program.program_array.insert(row, drawing)
            self.load_all(row + 1)
            self.parameter_widgets[key].button.setChecked(True)
            rows = [row]
        self.handler.pick_rows = rows
        self.pick_cancel.setEnabled(True)
        self.visualization.show_for_picking()
        self.show_pick_hint()

    def reverse_path(self):
        # the button of a path: the selected cycle mills the same material in the other direction
        try:
            self.handler.active_cycle.reverse()
        except PathError as error:
            self.show_problem(error.text)
            return
        self.show_dragged_values()
        self.refresh_parameter_inputs("RIGHT")
        self.record_change()

    def show_pick_hint(self, error = ""):
        if self.pick_key == "ISLANDS":
            self.show_hint(tr("**Click the closed contours of the drawing in the view that stay standing**, a click on an "
                              "island removes it. Ctrl + Shift + click puts one together from single elements. Escape or "
                              "\"From Geometry\" ends it."), error)
            return
        if self.pick_key in self.handler.active_cycle.collected_params:
            self.show_hint(tr("**Click the circles of the drawing in the view to drill**, a click on one that is already a hole "
                              "removes it. Escape or \"From Geometry\" ends it."), error)
            return
        self.show_hint(tr("**Click a contour of the drawing in the view**, its copy replaces the path. Ctrl + click adds "
                          "connected contours, Ctrl + Shift + click a single element. Escape or \"From Geometry\" ends it."), error)

    def stop_picking(self):
        self.handler.pick_rows = None
        self.pick_cancel.setEnabled(False)
        widget = self.parameter_widgets.get(self.pick_key)
        if widget is not None and widget.button is not None:
            widget.button.setChecked(False)
        self.visualization.refresh_2d()
        self.visualization.refresh_3d()
        self.show_cycle_hint()

    def pick_contour(self, row, element, add, single):
        # a click while a path is taken from a drawing. With add the choice goes on, to put the path together
        cycle = self.handler.active_cycle
        drawing = self.handler.active_program.program_array[row]
        collects = self.pick_key in cycle.collected_params # every click adds or removes one, only single elements are put together
        if not (single if collects else add) or self.pick_selection is None or self.pick_selection.cycle is not drawing:
            self.pick_selection = ContourSelection(drawing)
        self.pick_selection.click(element, add, single)
        try:
            contours = self.pick_selection.contours()
        except PathError as error:
            self.show_pick_hint(error.text)
            return
        if len(contours) > 1:
            self.show_pick_hint(tr("The chosen contours aren't connected, the path has to be a single line."))
        if len(contours) != 1:
            return
        if not contours[0].closed and cycle.takes_closed_contours:
            self.show_pick_hint(tr("This contour isn't closed, a pocket and its islands need closed ones."))
            return
        if collects or cycle.takes_closed_contours:
            try:
                cycle.take_contour(self.pick_key, contours[0].path)
            except PathError as error:
                self.show_pick_hint(error.text)
                return
        else:
            cycle.update_parameter(self.pick_key, contours[0].path_for(cycle).text())
        self.show_dragged_values()
        self.record_change()
        if collects:
            self.pick_selection = None
        if add or collects:
            self.show_pick_hint()
        else:
            self.stop_picking()

    def create_from_contours(self, kind):
        # cycles from the chosen contours, they get selected to set their depth
        try:
            cycles, lost, open_side = self.handler.add_from_contours(kind, self.library)
        except PathError as error:
            self.show_problem(error.text)
            return
        if not cycles:
            return
        self.select_cycles(cycles, cycles[0])
        left = max(cycle.value("OFFSET") for cycle in cycles) if kind == UNDERCUT else 0
        if left > UNDERCUT_LEFT:
            self.show_problem(tr("This cutter only gets to {distance} mm from the edge under the material (Offset), closer it "
                                 "would cut into the part. A thinner neck or a matching flank angle gets closer.").format(
                distance=f"{left:g}"))
        elif lost:
            self.show_problem(tr("{count} open lines inside the pocket aren't islands, it mills over them. Only closed "
                                 "contours stay standing.").format(count=lost))
        elif open_side:
            self.show_problem(tr("This floor has a side without a wall. The pocket stops at its edge, so material stays in the "
                                 "corners there. Face instead of Pocket goes over the open sides."))

    @staticmethod
    def new_pattern(pattern_class, inner_class):
        pattern, inner = pattern_class(), inner_class()
        inner.level = 1
        return [pattern, inner]

    def modify_program_clicked(self):
        menu = QMenu()
        action_undo = menu.addAction(f"{tr('Undo')}\t{UNDO_KEY}")
        action_undo.setEnabled(self.handler.history.can_undo())
        action_redo = menu.addAction(f"{tr('Redo')}\t{REDO_KEY}")
        action_redo.setEnabled(self.handler.history.can_redo())
        menu.addSeparator()
        one = len(self.handler.active_program.operations()) == 1
        shift = tr("Shift all Cycles") if one else tr("Shift all Cycles of this Operation")
        rotate = tr("Rotate all Cycles") if one else tr("Rotate all Cycles of this Operation")
        action_shift = menu.addAction(f"{shift}\t{SHIFT_ALL_KEY}")
        action_rotate = menu.addAction(f"{rotate}\t{ROTATE_ALL_KEY}")
        action = menu.exec(QCursor.pos())
        if action == action_undo:
            self.undo()
        if action == action_redo:
            self.redo()
        if action == action_shift:
            self.shift_all_cycles()
        if action == action_rotate:
            self.rotate_all_cycles()

    def shift_all_cycles(self):
        self.handler.shift_all_cycles(self.handler.show_shift_menu())
        self.load_all()

    def rotate_all_cycles(self):
        if not all(self.handler.active_program.program_array[row].rotatable() for row in self.handler.operation()):
            QMessageBox.information(self, tr("Rotate all Cycles"), tr(
                "The program contains a grid pattern or a Rotate Axes. A grid always runs along X and Y and the angles "
                "of the axes don't turn with the program, so it can't be rotated."))
            return
        self.handler.rotate_all_cycles(self.handler.show_rotate_menu())
        self.load_all()

    def cycle_selected_clicked(self):
        # a click, Ctrl + click or Shift + click: keeps what Qt selected. Ctrl + click on a selected cycle deselects it,
        # then the last selected one shows its parameters
        rows = sorted(self.cycles_list.row(item) for item in self.cycles_list.selectedItems())
        row = self.cycles_list.currentRow()
        if rows and row not in rows:
            row = rows[-1]
        self.load_all(row, rows)

    def save_program_clicked(self):
        # True if the program was saved
        program = self.handler.active_program
        try:
            program.save()
        except OSError as error:
            QMessageBox.critical(self, tr("Save Program"), tr("Could not save {file}:\n{error}").format(file=program.file_path, error=error))
            return False
        self.handler.mark_saved()
        add_recent_program(program.file_path)
        self.show_program_name()
        self.hint_label.show_success(tr("✓  Saved {file} at {time}").format(file=program.file_name, time=time.strftime('%H:%M:%S')))
        self.saved_timer.start()
        return True

    def export_clicked(self):
        # the program as it is, saved or not, as G-code for a controller
        dialog = ExportDialog(self.handler.active_program, self.library, self.handler.active_cycle_index, self)
        if dialog.exec():
            files = ", ".join(os.path.basename(path) for path in dialog.paths)
            self.hint_label.show_success(tr("✓  Exported {files}").format(files=files))
            self.saved_timer.start()

    def confirm_discard(self):
        # before the program is replaced or the window closes: True if it may go, after saving if the user wants
        if not self.handler.modified():
            return True
        name = self.handler.active_program.file_name
        answer = QMessageBox.question(self, tr("Unsaved Changes"),
                                      tr("{name} has changes that aren't saved. Save them?").format(name=name),
                                      QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if answer == QMessageBox.Save:
            return self.save_program_clicked()
        return answer == QMessageBox.Discard

    def restore_hint(self):
        # the hint that was replaced by the save message, also if the selection changed in the meantime
        if self.hint_key is not None:
            self.show_parameter_hint(self.hint_key)
        else:
            self.show_cycle_hint()

    def load_program_clicked(self):
        # the programs opened last, and "Browse..." for any other one. Without recent programs the file dialog
        paths = recent_programs()
        if not paths:
            self.browse_program()
            return
        menu = QMenu()
        menu.setToolTipsVisible(True)
        action_browse = menu.addAction(f"{tr('Browse...')}\t{LOAD_KEY}")
        menu.addSeparator()
        actions = {}
        for path, label in zip(paths, menu_labels(paths)):
            action = menu.addAction(label)
            action.setToolTip(path)
            actions[action] = path
        action = menu.exec(QCursor.pos())
        if action == action_browse:
            self.browse_program()
        elif action in actions:
            self.open_program(actions[action])

    def browse_program(self):
        if not self.confirm_discard():
            return
        gcodes_dir = os.path.join(os.path.dirname(__file__), "../Gcodes")
        gcodes_dir = os.path.abspath(gcodes_dir)
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            tr("Open Program"),
            gcodes_dir,
            PROGRAM_FILTER
        )
        if file_name: # else the dialog was cancelled
            self.open_program(file_name, confirmed=True)

    def open_program(self, file_name, confirmed = False):
        if not confirmed and not self.confirm_discard():
            return
        if self.handler.load_program(file_name):
            add_recent_program(file_name)
        self.load_all()

    def create_program_clicked(self):
        if not self.confirm_discard():
            return
        gcodes_dir = os.path.join(os.path.dirname(__file__), "../Gcodes")
        gcodes_dir = os.path.abspath(gcodes_dir)
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            tr("New Program"),
            gcodes_dir,
            PROGRAM_FILTER
        )
        if not file_name:
            return # dialog cancelled
        if not os.path.splitext(file_name)[1]:
            file_name += EXTENSION
        self.handler.new_program(file_name)
        try:
            self.handler.active_program.save()
        except OSError as error:
            QMessageBox.critical(self, tr("New Program"), tr("Could not create {file}:\n{error}").format(file=file_name, error=error))
        add_recent_program(file_name)
        self.load_all()


    def update_params_list(self, cycle):
        self.param_list.clear()
        self.handler.active_program.sync_stock(self.library, self.handler.machine_model)
        self.param_label.setText(self.active_label())
        self.parameter_widgets = {} # key: widget, to mark the parameters of errors
        self.name_input = None
        if self.handler.active_cycle_index > 0:
            widget = ParameterItemWidget(tr("Name"), cycle.title)
            widget.input.setPlaceholderText(type(cycle).name)
            widget.input.textChanged.connect(self.name_changed)
            widget.input.focused.connect(self.show_name_hint)
            widget.label.clicked.connect(self.show_name_hint)
            self.add_parameter_row(widget, tr("Name"))
            widget.label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred) # the text input would take all the room
            self.name_input = widget.input
        for key in cycle.params:
            self.add_parameter(key)
            if key == "AUTO" and cycle.starts_operation and self.part_points() is not None:
                button = QPushButton(tr("Size from Part..."))
                button.setToolTip(tr("Sets the size of the stock to the imported part with the margins you choose"))
                button.clicked.connect(self.fit_stock)
                item = QListWidgetItem(self.param_list)
                item.setSizeHint(QSize(1, button.sizeHint().height()))
                self.param_list.setItemWidget(item, button)
        self.show_cycle_hint()

    def part_points(self):
        # corners of the imported parts of the selected operation, None without one
        return Parts(self.handler.active_program).points(self.handler.active_cycle_index)

    def fit_stock(self):
        # the size of the selected stock from the imported part and margins
        rows = [ParameterItemWidget(label, margin) for label, margin in zip(
            (tr("Margin at the Sides"), tr("Margin above"), tr("Margin below")), appSettings.saved_margins())]
        dialog = ValueDialog(rows) # keep a reference, the inputs are deleted with the dialog
        if not dialog.exec_at_cursor():
            return
        margins = [max(row.input.value(), 0.0) for row in rows]
        appSettings.save_margins(margins)
        self.handler.active_cycle.fit(self.part_points(), *margins)
        self.load_all(self.handler.active_cycle_index)

    def add_parameter(self, key):
        # the row of a parameter of the active cycle at the end of the list
        cycle = self.handler.active_cycle
        para = cycle.params
        if key in cycle.tool_params:
            widget = ParameterToolWidget(para[key][0], self.library, int(para[key][1]))
            widget.input.currentIndexChanged.connect(
                lambda index, k=key, w=widget: self.parameter_changed(k, w.input.itemData(index))
            )
        elif key in cycle.material_params:
            widget = ParameterMaterialWidget(para[key][0], self.library, str(para[key][1]))
            widget.input.currentIndexChanged.connect(
                lambda index, k=key, w=widget: self.parameter_changed(k, w.input.itemData(index))
            )
        elif key in cycle.choice_params:
            choices = list(cycle.choice_params[key])
            if para[key][1] not in [value for _, value in choices]:
                choices.append((str(para[key][1]), para[key][1])) # written by hand, an error of the cycle
            widget = ParameterChoiceWidget(para[key][0], choices, para[key][1])
            widget.input.currentIndexChanged.connect(
                lambda index, k=key, w=widget: self.parameter_changed(k, w.input.itemData(index))
            )
        elif key in cycle.text_params:
            button = tr("From Geometry") if key in cycle.drawing_params else None
            widget = ParameterTextWidget(para[key][0], para[key][1], button=button, reverse=cycle.reversible)
            if cycle.reversible:
                widget.reverse_button.clicked.connect(self.reverse_path)
            if button is not None:
                widget.button.setToolTip(tr("Copies contours of an imported drawing or part: press it, then click them in the view. "
                                            "Without a drawing in this plane it loads one"))
                widget.button.clicked.connect(lambda checked, k=key: self.pick_clicked(k, checked))
            widget.input.textChanged.connect(
                lambda k=key, w=widget: self.parameter_changed(k, w.input.toPlainText())
            )
        elif key in cycle.bool_params:
            widget = ParameterCheckboxWidget(para[key][0])
            widget.input.setChecked(bool(para[key][1]))
            widget.input.toggled.connect(lambda checked, k=key: self.parameter_changed(k, float(checked)))
        else:
            widget = ParameterItemWidget(para[key][0], para[key][1])
            widget.input.textChanged.connect(
                lambda value, k=key: self.parameter_changed(k, value)
            )
        self.add_parameter_row(widget, para[key][0])
        widget.input.focused.connect(lambda k=key: self.show_parameter_hint(k))
        widget.label.clicked.connect(lambda k=key: self.parameter_label_clicked(k))
        self.parameter_widgets[key] = widget

    def update_parameter_rows(self):
        # a change can give the cycle other parameters (the layers of a turned part): only the rows from the first
        # different one on are made again, the input that is used stays
        keys, shown = list(self.handler.active_cycle.params), list(self.parameter_widgets)
        if keys == shown:
            return
        same = next((i for i, (new, old) in enumerate(zip(keys, shown)) if new != old), min(len(keys), len(shown)))
        first = self.param_list.count() - len(shown) + same # the name is above them
        while self.param_list.count() > first:
            item = self.param_list.item(first)
            widget = self.param_list.itemWidget(item)
            self.param_list.removeItemWidget(item)
            self.param_list.takeItem(first)
            widget.deleteLater()
        for key in shown[same:]:
            del self.parameter_widgets[key]
        for key in keys[same:]:
            self.add_parameter(key)

    def add_parameter_row(self, widget, label):
        # the row as high as it needs and as wide as the list: the input stays in view on the right,
        # a label that is too long is cut off (the full text is in the tooltip) instead of making the list scroll
        widget.label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        widget.label.setToolTip(label)
        item = QListWidgetItem(self.param_list)
        item.setSizeHint(QSize(1, widget.sizeHint().height()))
        self.param_list.setItemWidget(item, widget)

    def parameter_label_clicked(self, key):
        # the hint and pictures of the parameter without editing it. An input of the list loses the focus,
        # so a click into it shows its own hint again
        focused = QApplication.focusWidget()
        if focused is not None and self.param_list.isAncestorOf(focused):
            focused.clearFocus()
        self.show_parameter_hint(key)

    def parameter_changed(self, key, value):
        if not isinstance(self.handler.active_cycle.params[key][1], str):
            value = evaluate(value) # also a calculation like 40/2
            if value is None:
                return # incomplete input like "" or "-" or "40/", keep the last value
        self.handler.update_parameter(key, value)
        merge_key = (self.handler.active_cycle_index, key) # typing in one parameter is one undo step
        # some cycles show a parameter in their name, e.g. "Tool Change: T2"
        self.show_active_label()
        self.update_parameter_rows()
        self.refresh_parameter_inputs(key)
        self.cycles_list.mark_errors() # a tool change also changes the errors of the following cycles
        self.update_visualization()
        if self.hint_key is not None:
            self.show_parameter_hint(self.hint_key) # hints can contain values calculated from the parameters
        else:
            self.show_cycle_hint()
        self.record_change(merge_key)

    def point_drag_started(self, height):
        cycle = self.handler.active_cycle
        self.drag_start_values = cycle.z_drag_state() if height else cycle.drag_state()

    def point_dragged(self, height, point, x, y, whole):
        # a handle moved: a point or size (with Shift the whole cycle), or with height the floor or the top at y
        # (with Shift both). Always from the start of the drag, so releasing Shift puts the other points back
        cycle = self.handler.active_cycle
        if height:
            cycle.drag_z(self.drag_start_values, point, y, whole)
        else:
            cycle.drag_handle(self.drag_start_values, point, x, y, whole)
        self.show_dragged_values()

    def point_drag_cancelled(self):
        self.handler.active_cycle.restore_drag_state(self.drag_start_values)
        self.show_dragged_values()

    def show_dragged_values(self):
        # parameters changed from the view: the inputs show them without each one being an undo step
        cycle = self.handler.active_cycle
        for key, widget in self.parameter_widgets.items():
            if any(key in keys for keys in (cycle.bool_params, cycle.tool_params, cycle.material_params,
                                            cycle.choice_params)):
                continue
            value = str(cycle.params[key][1])
            widget.input.blockSignals(True)
            if key in cycle.text_params:
                if widget.input.toPlainText() != value:
                    widget.input.setPlainText(value)
            elif widget.input.text() != value:
                widget.input.setText(value)
            widget.input.blockSignals(False)
        self.cycles_list.mark_errors()
        self.update_visualization()
        if self.hint_key is not None:
            self.show_parameter_hint(self.hint_key)
        else:
            self.show_cycle_hint()
        self.show_program_name()

    def show_active_label(self):
        self.cycles_list.item(self.handler.active_cycle_index).setText(self.active_label())
        self.param_label.setText(self.active_label())

    def active_label(self):
        return self.handler.active_program.label(self.handler.active_cycle_index)

    def refresh_parameter_inputs(self, changed_key):
        # checkboxes and values can depend on each other: a typed stock size clears "Size from Cycles",
        # setting it fills in the calculated size. Not the other inputs while typing, that would move the cursor
        cycle = self.handler.active_cycle
        if not cycle.bool_params and not cycle.derived_params():
            return
        if changed_key in cycle.bool_params or cycle.derived_params():
            self.handler.active_program.sync_stock(self.library, self.handler.machine_model)
        derived = cycle.derived_params()
        for key, widget in self.parameter_widgets.items():
            if key in cycle.material_params or key in cycle.choice_params:
                continue # a dropdown, only changed by itself
            widget.input.blockSignals(True)
            if key in cycle.bool_params:
                widget.input.setChecked(bool(cycle.params[key][1]))
            elif (changed_key in cycle.bool_params or key in derived) and key not in cycle.text_params \
                    and key != changed_key: # not the input that is typed in
                widget.input.setText(str(cycle.params[key][1]))
            widget.input.blockSignals(False)

    def cycle_errors(self):
        return self.handler.active_program.errors(self.handler.active_cycle_index, self.library)

    def show_hint(self, text, error = "", sketches = (), warning = ""):
        self.hint_key = None
        self.hint_label.setText(text, error, warning)
        self.hint_label.set_sketches(sketches)

    def show_cycle_hint(self):
        # description of the selected cycle, its errors in red and its warning above it, its pictures left of it
        cycle = self.handler.active_cycle
        errors = self.cycle_errors()
        error = (tr("Error: ") + " ".join(error.text for error in errors)) if errors else ""
        off = "" if cycle.enabled else tr("**Turned off, the machine skips it** (tick it in the list to turn it on). ")
        self.show_hint(f"**{cycle.name}:** {off}{cycle.description}", error, cycle.sketches(None),
                       cycle.part_warning if cycle.enabled else "")
        self.mark_error_parameters(errors)

    def mark_error_parameters(self, errors):
        # red input for each parameter that is the clear reason of an error
        keys = {error.key for error in errors}
        for key, widget in self.parameter_widgets.items():
            widget.set_error(key in keys)

    def show_parameter_hint(self, key):
        # hint of the parameter, the errors it is the reason of in red above it
        cycle = self.handler.active_cycle
        if key not in cycle.params:
            return # focus moved to an input of the previous cycle while the list is rebuilt
        # the parameter name bold in front, hints start with "Name: " or without it
        label = cycle.params[key][0]
        text = cycle.hint(key).removeprefix(label + ":").strip()
        text = f"**{label}:** {text}" if text else f"**{label}**"
        errors = self.cycle_errors()
        error = " ".join(error.text for error in errors if error.key == key)
        self.hint_label.setText(text, (tr("Error: ") + error) if error else "")
        # the parameter highlighted in the pictures, the one of its current value framed
        self.hint_label.set_sketches(cycle.sketches(key), key, cycle.selected_sketch(key))
        self.hint_key = key
        self.mark_error_parameters(errors)
