import os
import time
from functools import partial

from PySide6.QtCore import QMimeData, QSize, QTimer
from PySide6.QtGui import QCursor, QKeySequence, QShortcut, Qt
from PySide6.QtWidgets import QHBoxLayout, QWidget, QVBoxLayout, QListWidget, QPushButton, QCheckBox, QButtonGroup, \
    QListWidgetItem, QFileDialog, QMenu, QSplitter, QLabel, QMessageBox, QStackedWidget, QSizePolicy, QListView, QApplication

from Backend.cycle import Cycle
from Backend.Cycles.cycleCustomGcode import CycleCustomGcode
from Backend.program import Program
from Backend.expression import evaluate
import Backend.Cycles # registers all cycle classes
from Frontend.CustomElements.XZVisualizationScene import XZVisualizationScene
from Frontend.CustomElements.cycleIcon import cycle_icon
from Frontend.CustomElements.cyclesListWidget import CyclesListWidget
from Frontend.CustomElements.hintBar import HintBar

from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget, ParameterItemWidget, \
    ParameterToolWidget, ParameterCheckboxWidget, ParameterTextWidget, ParameterMaterialWidget
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.XYVisualizationScene import XYVisualizationScene
from Frontend.CustomElements.view3D import View3D
from Frontend.CustomElements.visualizationView import VisualizationView
from Frontend.colors import Colors
from Frontend.mainPageHandler import MainPageHandler
from Frontend.recentPrograms import add_recent_program, menu_labels, recent_programs
from Frontend.CustomElements.userLabels import UserBigLabel


ADD_CYCLE_KEY = "Ctrl+Shift+A"
ADD_OTHER_KEY = "Ctrl+Shift+O"
SHIFT_ALL_KEY = "Ctrl+Shift+T"
ROTATE_ALL_KEY = "Ctrl+Shift+R"
SAVE_KEY = "Ctrl+S"
LOAD_KEY = "Ctrl+O"
NEW_KEY = "Ctrl+N"
UNDO_KEY = "Ctrl+Z"
REDO_KEY = "Ctrl+Y"
SAVED_MESSAGE_MS = 3000 # how long the hint bar confirms a save
CLIPBOARD_FORMAT = "application/x-simplecam-cycles" # copied cycles, besides the same text as plain text


class MainPage(QWidget):
    CYCLES_MIN_WIDTH = 150 # px, the cycle list grows for longer names

    def __init__(self, switch_page, library):
        super().__init__()
        self.setStyleSheet(f"background-color: {Colors.background_page};")
        self.handler = MainPageHandler()
        self.library = library # shared with the tools page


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
        cycles_widget = UserInteractWidget()
        cycles_widget.setFixedWidth(self.CYCLES_MIN_WIDTH) # wider for long names, fit_cycles_width()
        self.cycles_widget = cycles_widget
        self.cycles_list = CyclesListWidget(handler=self.handler, library=self.library)
        cycles_box = QVBoxLayout(cycles_widget)
        cycles_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.program_label = UserBigLabel("Program")
        cycles_box.addWidget(self.program_label)
        cycles_box.addWidget(self.cycles_list)

        # Parameters Box
        param_widget = UserNoInteractWidget()
        param_widget.setFixedWidth(240)
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.param_label = UserBigLabel("Parameters")
        param_box.addWidget(self.param_label)
        self.param_list = QListWidget()
        self.param_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff) # the rows fit its width
        # lay the rows out again when the list gets its size: the first program is loaded before the window is shown,
        # then the rows would keep the default width and push the inputs out of view
        self.param_list.setResizeMode(QListView.Adjust)
        param_box.addWidget(self.param_list)

        # Visualization Box
        visu_widget = UserNoInteractWidget()


        splitter = QSplitter(Qt.Vertical)
        visu_box = QVBoxLayout(visu_widget)
        visu_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.xy_visualization = VisualizationView(scene_class=XYVisualizationScene)
        self.xz_visualization = VisualizationView(scene_class=XZVisualizationScene)
        splitter.addWidget(self.xy_visualization)
        splitter.addWidget(self.xz_visualization)
        # XY 2/3, XZ 1/3 of the height, also after resizing the window
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([2000, 1000])

        # the 2D views or the 3D view, the button in the header switches
        self.view_3d = View3D()
        self.visu_stack = QStackedWidget()
        self.visu_stack.addWidget(splitter)
        self.visu_stack.addWidget(self.view_3d)
        # 2D or 3D as two tabs, the active one highlighted (a single button would have to name the other one)
        self.view_2d_tab = QPushButton("2D")
        self.view_3d_tab = QPushButton("3D")
        view_tabs = QButtonGroup(self)
        for tab in (self.view_2d_tab, self.view_3d_tab):
            tab.setCheckable(True)
            tab.setFixedWidth(50)
            tab.setStyleSheet(f"QPushButton {{ background-color: {Colors.background_button}; }}"
                              f"QPushButton:checked {{ background-color: {Colors.background_page}; color: white; }}")
            view_tabs.addButton(tab)
        self.view_2d_tab.setChecked(True)
        self.grid_box = QCheckBox("Grid")
        self.grid_box.setChecked(True)
        self.grid_box.setToolTip("Ticked: the 3D view shows the grid and the axes")
        self.grid_box.hide() # only for the 3D view
        # the views show the cycles up to the selected one (stepping through the program) or all of them
        # a checkbox, its tick shows the state (a button would have to name the other one)
        self.show_all_box = QCheckBox("Show all cycles")
        self.show_all_box.setToolTip("Ticked: the views show the whole program. "
                                     "Not ticked: only the cycles up to the selected one, to step through the program")
        for box in (self.show_all_box, self.grid_box):
            box.setStyleSheet(f"QCheckBox {{ background-color: {Colors.background_button}; color: black; "
                              f"font-weight: bold; padding: 0px 8px; }}")
        visu_header = QHBoxLayout()
        visu_header.setContentsMargins(0, 0, 0, 0)
        visu_header.setSpacing(0)
        visu_header.addWidget(UserBigLabel("Visualization"))
        visu_header.addWidget(self.grid_box)
        visu_header.addWidget(self.show_all_box)
        visu_header.addWidget(self.view_2d_tab)
        visu_header.addWidget(self.view_3d_tab)
        visu_box.addLayout(visu_header)
        visu_box.addWidget(self.visu_stack)

        # Main middle Box
        middle_widget = QWidget()
        middle_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        middle = QHBoxLayout(middle_widget)
        middle.addWidget(cycles_widget)
        middle.addWidget(param_widget)
        middle.addWidget(visu_widget)

        ################################################################################################################
        ############################### Bottom bar
        ################################################################################################################
        bottom_bar_widget = QWidget()
        bottom_bar_widget.setStyleSheet(f"background-color: {Colors.background_medium};")
        bottom_bar_widget.setFixedHeight(110)

        add_cycle_widget = UserInteractWidget()
        add_cycle_box = QVBoxLayout(add_cycle_widget)
        add_cycle_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom



        bottom_bar = QHBoxLayout(bottom_bar_widget)

        self.add_cycle_button = PushButton("Add Cycle")
        add_cycle_box.addWidget(self.add_cycle_button)
        bottom_bar.addWidget(self.add_cycle_button)

        self.add_other_button = PushButton("Add Other")
        bottom_bar.addWidget(self.add_other_button)

        self.modify_program_button = PushButton("Modify Program")
        bottom_bar.addWidget(self.modify_program_button)

        save_program_widget = UserInteractWidget()
        save_program_widget.setStyleSheet(f"background-color: {Colors.background_button};") # holds buttons
        save_program_box = QVBoxLayout(save_program_widget)
        save_program_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.save_program_button = QPushButton("Save Program")
        save_program_box.addWidget(self.save_program_button)
        self.load_program_button = QPushButton("Load Program")
        save_program_box.addWidget(self.load_program_button)
        self.create_program_button = QPushButton("Create new Program")
        save_program_box.addWidget(self.create_program_button)
        bottom_bar.addWidget(save_program_widget)

        prepare_button = PushButton("Prepare")
        prepare_button.clicked.connect(lambda: switch_page(1))
        bottom_bar.addWidget(prepare_button)
        help_button = PushButton("Help")
        help_button.clicked.connect(lambda: switch_page(10))
        bottom_bar.addWidget(help_button)

        ################################################################################################################
        ############################### Combine into a main vertical layout
        ################################################################################################################
        main_layout = QVBoxLayout()
        main_layout.addWidget(top_bar_widget)
        main_layout.addWidget(middle_widget)
        main_layout.addWidget(bottom_bar_widget)

        # Apply layout to the widget
        self.setLayout(main_layout)

        for button, key in ((self.add_cycle_button, ADD_CYCLE_KEY), (self.add_other_button, ADD_OTHER_KEY),
                            (self.save_program_button, SAVE_KEY), (self.load_program_button, LOAD_KEY),
                            (self.create_program_button, NEW_KEY)):
            button.setToolTip(key)

        # Connect Buttons
        self.cycles_list.itemClicked.connect(self.cycle_selected_clicked)

        self.add_cycle_button.clicked.connect(self.add_button_clicked)
        self.add_other_button.clicked.connect(self.add_other_clicked)
        self.modify_program_button.clicked.connect(self.modify_program_clicked)
        self.save_program_button.clicked.connect(self.save_program_clicked)
        self.load_program_button.clicked.connect(self.load_program_clicked)
        self.create_program_button.clicked.connect(self.create_program_clicked)
        self.view_3d_tab.toggled.connect(self.set_3d_view)
        self.grid_box.toggled.connect(self.view_3d.set_grid_visible)
        self.show_all_box.toggled.connect(self.set_show_all)

        # Connect Signals
        self.cycles_list.cycle_deleted.connect(self.load_all)
        self.cycles_list.clipboard_requested.connect(self.clipboard_requested)
        self.cycles_list.cycle_shifted.connect(self.load_all)
        self.cycles_list.cycle_moved.connect(self.cycle_moved)
        self.cycles_list.cycle_dropped.connect(self.load_all) # selects the dropped cycle
        self.xy_visualization.scaleChanged.connect(self.xz_visualization.scaleView)
        self.xz_visualization.scaleChanged.connect(self.xy_visualization.scaleView)
        self.xy_visualization.hScrollChanged.connect(self.xz_visualization.setHScroll)
        self.xz_visualization.hScrollChanged.connect(self.xy_visualization.setHScroll)
        self.xy_visualization.cycleClicked.connect(self.load_all)
        self.xz_visualization.cycleClicked.connect(self.load_all)
        # the cycle under the mouse in the list or a 2D view is highlighted in all of them and in the 3D view
        for source in (self.cycles_list, self.xy_visualization, self.xz_visualization):
            source.cycleHovered.connect(self.set_hovered_cycle)
        for view in (self.xy_visualization, self.xz_visualization):
            view.pointDragStarted.connect(self.point_drag_started)
            view.pointDragged.connect(self.point_dragged)
            view.pointDragFinished.connect(self.record_change) # the whole drag is one undo step
            view.pointDragCancelled.connect(self.point_drag_cancelled)
        self.drag_start_values = {} # parameter values of the points when a drag in the view started
        self.add_shortcuts()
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
                                    (ADD_CYCLE_KEY, self.add_button_clicked, False),
                                    (ADD_OTHER_KEY, self.add_other_clicked, False),
                                    (SHIFT_ALL_KEY, self.shift_all_cycles, False),
                                    (ROTATE_ALL_KEY, self.rotate_all_cycles, False),
                                    (SAVE_KEY, self.save_program_clicked, False),
                                    (LOAD_KEY, self.browse_program, False),
                                    (NEW_KEY, self.create_program_clicked, False),
                                    (UNDO_KEY, self.undo, True),
                                    (REDO_KEY, self.redo, True),
                                    ("Ctrl+Shift+Z", self.redo, True)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(repeat) # holding a key must not delete or duplicate a whole row of cycles
            shortcut.activated.connect(action)

    def selected_row(self):
        # row of the selected cycle if a cycle action can work on it, else None (nothing selected, or the stock)
        row = self.handler.active_cycle_index
        cycles = self.handler.active_program.program_array
        return row if 0 <= row < len(cycles) and not cycles[row].pinned else None

    def move_selected(self, up):
        row = self.selected_row()
        if row is not None:
            (self.handler.move_cycle_up if up else self.handler.move_cycle_down)(row)
            self.handler.update_active_cycle_index()
            self.load_all(self.handler.active_cycle_index)

    def duplicate_selected(self):
        row = self.selected_row()
        if row is not None:
            self.handler.duplicate_cycle(row)
            self.load_all(row + 1) # the copy, so that it can be edited right away

    def shift_selected(self):
        row = self.selected_row()
        if row is not None and self.handler.active_cycle.movable():
            self.handler.shift_cycle(row, self.handler.show_shift_menu())
            self.load_all(row)

    def rotate_selected(self):
        row = self.selected_row()
        if row is not None and self.handler.active_cycle.movable() and self.handler.active_cycle.rotatable():
            self.handler.rotate_cycle(row, self.handler.show_rotate_menu())
            self.load_all(row)

    def clipboard_requested(self, action, row):
        # from the right-click menu: the clicked row (-1: the last one) becomes the selected one, then like the hotkey
        self.load_all(row if row >= 0 else self.cycles_list.count() - 1)
        {"copy": self.copy_selected, "cut": self.cut_selected, "paste": self.paste_cycles}[action]()

    def copy_selected(self):
        # the cycle as its G-code lines, the same text as in a program file. The own format marks it as cycles, so
        # paste takes custom G-code from it too; as plain text it can be pasted into an editor or another program
        row = self.selected_row()
        if row is None:
            return False
        text = self.handler.active_cycle.create_gcode()
        data = QMimeData()
        data.setText(text)
        data.setData(CLIPBOARD_FORMAT, text.encode("utf-8"))
        QApplication.clipboard().setMimeData(data)
        self.hint_label.show_success(f"✓  Copied {self.active_label()}. Paste it with {CyclesListWidget.SHORTCUTS['paste']} "
                                     f"below the selected cycle, also in another program.")
        self.saved_timer.start()
        return True

    def cut_selected(self):
        if self.copy_selected():
            self.delete_selected()

    def paste_cycles(self):
        # the cycles of the clipboard below the selected one. Plain text (e.g. copied from a program file in an
        # editor) only if every line is a cycle: any other text would become custom G-code lines
        data = QApplication.clipboard().mimeData()
        own = data.hasFormat(CLIPBOARD_FORMAT)
        text = bytes(data.data(CLIPBOARD_FORMAT)).decode("utf-8") if own else data.text()
        cycles = Program.parse_cycles(text.splitlines())
        if not cycles or (not own and any(isinstance(cycle, CycleCustomGcode) for cycle in cycles)):
            self.hint_label.setText("", "Paste: the clipboard holds no cycles. Copy a cycle in the list first "
                                        f"({CyclesListWidget.SHORTCUTS['copy']}), or lines of a program file.")
            self.saved_timer.start() # back to the hint after a moment
            return
        self.load_all(self.handler.insert_cycles(cycles)) # selects the last pasted cycle

    def delete_selected(self):
        row = self.selected_row()
        if row is not None:
            self.handler.delete_cycle(row)
            self.load_all(min(row, len(self.handler.active_program.program_array) - 1)) # the next one, not the last

    def load_all(self, cycle_index = 9999):
        self.cycles_list.update()
        self.fit_cycles_width()
        if cycle_index == 9999:
            cycle_index = self.cycles_list.count() - 1
        if self.cycles_list.count() > cycle_index and cycle_index >= 0:
            self.handler.set_active_cycle(cycle_index)
            self.cycles_list.setCurrentRow(cycle_index)
            self.update_params_list(self.handler.active_cycle)
        else:
            self.param_list.clear()
            self.param_label.setText("Parameters")
            self.show_hint("Add a cycle with \"Add Cycle\" or load a program. Select a cycle to see what it does, "
                           "click into a parameter for an explanation.")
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
        # the cycle list as wide as its longest name, so that no name is cut off
        self.cycles_widget.setFixedWidth(max(self.CYCLES_MIN_WIDTH, self.cycles_list.fitting_width()))

    def update_visualization(self):
        self.handler.active_program.sync_stock(self.library)
        self.xy_visualization.update_visu(self.handler, self.library)
        self.xz_visualization.update_visu(self.handler, self.library)
        if self.visu_stack.currentWidget() is self.view_3d: # carving is only worth it while it is visible
            self.view_3d.update_visu(self.handler, self.library)

    def set_3d_view(self, show_3d):
        self.visu_stack.setCurrentWidget(self.view_3d if show_3d else self.visu_stack.widget(0))
        self.grid_box.setVisible(show_3d)
        self.update_visualization()

    def set_show_all(self, show_all):
        self.handler.show_all_cycles = show_all
        self.update_visualization()

    def set_hovered_cycle(self, index):
        # -1 for none. The stock isn't highlighted, it is the whole block
        cycles = self.handler.active_program.program_array
        if 0 <= index < len(cycles) and cycles[index].pinned:
            index = -1
        self.cycles_list.set_highlighted(index)
        for view in (self.xy_visualization, self.xz_visualization, self.view_3d):
            view.set_highlighted(index)

    def add_button_clicked(self):
        self.show_add_menu(other=False)

    def add_other_clicked(self):
        self.show_add_menu(other=True)

    def show_add_menu(self, other):
        # "Add Cycle" lists the machining cycles, "Add Other" the cycles with Cycle.other set (tool change, G-code)
        # each entry with the icon of the cycle list, a pattern with the icon of the pattern of that cycle
        menu = QMenu()
        action_map = {}
        ratio = self.devicePixelRatioF()
        for subclass in Cycle.__subclasses__():
            if subclass.pinned or subclass.other != other:
                continue
            if subclass.pattern:
                # a pattern repeats another cycle, the submenu asks which one
                inners = subclass.inner_classes()
                submenu = menu.addMenu(cycle_icon(subclass(inner_class=inners[0]), pixel_ratio=ratio), subclass.name)
                for inner in inners:
                    action = submenu.addAction(cycle_icon(subclass(inner_class=inner), pixel_ratio=ratio), inner.name)
                    action_map[action] = subclass, partial(subclass, inner_class=inner)
                continue
            action_map[menu.addAction(cycle_icon(subclass(), pixel_ratio=ratio), subclass.name)] = subclass, subclass
        selected_action = menu.exec(QCursor.pos())
        if selected_action:
            subclass, create_cycle = action_map[selected_action]
            if subclass.tool_params and not self.library.tools:
                QMessageBox.information(self, subclass.name, "There are no tools yet. "
                                        "Define a tool first with \"Prepare\".")
                return
            self.handler.add_cycle(create_cycle)
            for key in subclass.tool_params:
                # only existing tools: start with the first tool if the default number doesn't exist
                if self.library.get(int(self.handler.active_cycle.params[key][1])) is None:
                    self.handler.update_parameter(key, self.library.tools[0].number)
            self.load_all(self.handler.active_cycle_index)

    def modify_program_clicked(self):
        menu = QMenu()
        action_undo = menu.addAction(f"Undo\t{UNDO_KEY}")
        action_undo.setEnabled(self.handler.history.can_undo())
        action_redo = menu.addAction(f"Redo\t{REDO_KEY}")
        action_redo.setEnabled(self.handler.history.can_redo())
        menu.addSeparator()
        action_shift = menu.addAction(f"Shift all Cycles\t{SHIFT_ALL_KEY}")
        action_rotate = menu.addAction(f"Rotate all Cycles\t{ROTATE_ALL_KEY}")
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
        if not all(cycle.rotatable() for cycle in self.handler.active_program.program_array):
            QMessageBox.information(self, "Rotate all Cycles", "The program contains a grid pattern or a Rotate Axes. "
                                    "A grid always runs along X and Y and the angles of the axes don't turn with "
                                    "the program, so it can't be rotated.")
            return
        self.handler.rotate_all_cycles(self.handler.show_rotate_menu())
        self.load_all()

    def cycle_selected_clicked(self):
        row = self.cycles_list.currentRow()
        self.load_all(row)

    def save_program_clicked(self):
        # True if the program was saved
        program = self.handler.active_program
        try:
            program.save(self.library)
        except OSError as error:
            QMessageBox.critical(self, "Save Program", f"Could not save {program.file_path}:\n{error}")
            return False
        self.handler.mark_saved()
        add_recent_program(program.file_path)
        self.show_program_name()
        self.hint_label.show_success(f"✓  Saved {program.file_name} at {time.strftime('%H:%M:%S')}")
        self.saved_timer.start()
        warnings = program.save_warnings(self.library)
        if warnings:
            # saved anyway, the geometry and parameters are kept, but the machine would stop at these cycles
            QMessageBox.warning(self, "Save Program", f"{program.file_name} was saved, but it can't run completely:\n\n"
                                + "\n\n".join(warnings))
        return True

    def confirm_discard(self):
        # before the program is replaced or the window closes: True if it may go, after saving if the user wants
        if not self.handler.modified():
            return True
        name = self.handler.active_program.file_name
        answer = QMessageBox.question(self, "Unsaved Changes", f"{name} has changes that aren't saved. Save them?",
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
        action_browse = menu.addAction(f"Browse...\t{LOAD_KEY}")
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
            "Open G-Code File",
            gcodes_dir,
            "G-Code Files (*.gcode);;All Files (*)"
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
            "Open Text File",
            gcodes_dir,
            "Text Files (*.gcode);;All Files (*)"
        )
        if not file_name:
            return # dialog cancelled
        with open(file_name, "w", encoding="utf-8") as f:
            f.write("# " + os.path.basename(file_name) + "\n")

        self.handler.new_program(file_name)
        add_recent_program(file_name)
        self.load_all()


    def update_params_list(self, cycle):
        self.param_list.clear()
        self.handler.active_program.sync_stock(self.library)
        self.param_label.setText(self.active_label())
        self.parameter_widgets = {} # key: widget, to mark the parameters of errors
        para = cycle.params
        for key in para.keys():
            item = QListWidgetItem(self.param_list)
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
            elif key in cycle.text_params:
                widget = ParameterTextWidget(para[key][0], para[key][1])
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
            # the row as high as it needs and as wide as the list: the input stays in view on the right,
            # a label that is too long is cut off (the full text is in the tooltip) instead of making the list scroll
            widget.label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            widget.label.setToolTip(para[key][0])
            item.setSizeHint(QSize(1, widget.sizeHint().height()))
            self.param_list.addItem(item)
            self.param_list.setItemWidget(item, widget)
            widget.input.focused.connect(lambda k=key: self.show_parameter_hint(k))
            widget.label.clicked.connect(lambda k=key: self.parameter_label_clicked(k))
            self.parameter_widgets[key] = widget
        self.show_cycle_hint()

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
        self.cycles_list.item(self.handler.active_cycle_index).setText(self.active_label())
        self.fit_cycles_width()
        self.param_label.setText(self.active_label())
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
            if key in cycle.bool_params or key in cycle.tool_params or key in cycle.material_params:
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

    def active_label(self):
        return self.handler.active_program.label(self.handler.active_cycle_index)

    def refresh_parameter_inputs(self, changed_key):
        # checkboxes and values can depend on each other: a typed stock size clears "Size from Cycles",
        # setting it fills in the calculated size. Not the other inputs while typing, that would move the cursor
        cycle = self.handler.active_cycle
        if not cycle.bool_params:
            return
        if changed_key in cycle.bool_params:
            self.handler.active_program.sync_stock(self.library)
        for key, widget in self.parameter_widgets.items():
            if key in cycle.material_params:
                continue # a dropdown, only changed by itself
            widget.input.blockSignals(True)
            if key in cycle.bool_params:
                widget.input.setChecked(bool(cycle.params[key][1]))
            elif changed_key in cycle.bool_params and key not in cycle.text_params:
                widget.input.setText(str(cycle.params[key][1]))
            widget.input.blockSignals(False)

    def cycle_errors(self):
        return self.handler.active_program.errors(self.handler.active_cycle_index, self.library)

    def show_hint(self, text, error = "", sketches = ()):
        self.hint_key = None
        self.hint_label.setText(text, error)
        self.hint_label.set_sketches(sketches)

    def show_cycle_hint(self):
        # description of the selected cycle, its errors in red above it, its pictures left of it
        cycle = self.handler.active_cycle
        errors = self.cycle_errors()
        error = ("Error: " + " ".join(error.text for error in errors)) if errors else ""
        self.show_hint(f"**{cycle.name}:** {cycle.description}", error, cycle.sketches(None))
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
        self.hint_label.setText(text, ("Error: " + error) if error else "")
        # the parameter highlighted in the pictures, the one of its current value framed
        self.hint_label.set_sketches(cycle.sketches(key), key, cycle.selected_sketch(key))
        self.hint_key = key
        self.mark_error_parameters(errors)

    def cycle_moved(self):
        self.handler.update_active_cycle_index()
        self.cycles_list.setCurrentRow(self.handler.active_cycle_index)
        self.param_label.setText(self.active_label())
        self.record_change() # moved or duplicated from the right-click menu

    ################################################################################################################
    ############################### Add functionality to Buttons etc.
    ################################################################################################################


