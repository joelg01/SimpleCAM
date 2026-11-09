import os
from functools import partial

from PySide6.QtGui import QCursor, Qt
from PySide6.QtWidgets import QHBoxLayout, QWidget, QVBoxLayout, QListWidget, QPushButton, \
    QListWidgetItem, QFileDialog, QMenu, QSplitter, QLabel, QMessageBox, QStackedWidget

from Backend.cycle import Cycle
import Backend.Cycles # registers all cycle classes
from Backend.program import Program
from Frontend.CustomElements.XZVisualizationScene import XZVisualizationScene
from Frontend.CustomElements.cyclesListWidget import CyclesListWidget
from Frontend.CustomElements.hintBar import HintBar

from Frontend.CustomElements.userWidgets import UserInteractWidget, UserNoInteractWidget, ParameterItemWidget, \
    ParameterToolWidget, ParameterCheckboxWidget
from Frontend.CustomElements.pushButton import PushButton
from Frontend.CustomElements.XYVisualizationScene import XYVisualizationScene
from Frontend.CustomElements.view3D import View3D
from Frontend.CustomElements.visualizationView import VisualizationView
from Frontend.colors import Colors
from Frontend.mainPageHandler import MainPageHandler
from Frontend.CustomElements.userLabels import UserBigLabel


class MainPage(QWidget):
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
        cycles_widget.setFixedWidth(150)
        self.cycles_list = CyclesListWidget(handler=self.handler, library=self.library)
        cycles_box = QVBoxLayout(cycles_widget)
        cycles_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.program_label = UserBigLabel("Program")
        cycles_box.addWidget(self.program_label)
        cycles_box.addWidget(self.cycles_list)

        # Parameters Box
        param_widget = UserNoInteractWidget()
        param_widget.setFixedWidth(200)
        param_box = QVBoxLayout(param_widget)
        param_box.setContentsMargins(0, 0, 0, 0)  # left, top, right, bottom
        self.param_label = UserBigLabel("Parameters")
        param_box.addWidget(self.param_label)
        self.param_list = QListWidget()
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
        self.view_3d_button = QPushButton("3D View")
        self.grid_button = QPushButton("Hide Grid")
        self.grid_button.hide() # only for the 3D view
        for button in (self.grid_button, self.view_3d_button):
            button.setStyleSheet(f"background-color: {Colors.background_button};")
            button.setFixedWidth(80)
        visu_header = QHBoxLayout()
        visu_header.setContentsMargins(0, 0, 0, 0)
        visu_header.setSpacing(0)
        visu_header.addWidget(UserBigLabel("Visualization"))
        visu_header.addWidget(self.grid_button)
        visu_header.addWidget(self.view_3d_button)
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

        tools_button = PushButton("Define Tools")
        tools_button.clicked.connect(lambda: switch_page(1))
        bottom_bar.addWidget(tools_button)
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

        # Connect Buttons
        self.cycles_list.itemClicked.connect(self.cycle_selected_clicked)

        self.add_cycle_button.clicked.connect(self.add_button_clicked)
        self.add_other_button.clicked.connect(self.add_other_clicked)
        self.modify_program_button.clicked.connect(self.modify_program_clicked)
        self.save_program_button.clicked.connect(self.save_program_clicked)
        self.load_program_button.clicked.connect(self.load_program_clicked)
        self.create_program_button.clicked.connect(self.create_program_clicked)
        self.view_3d_button.clicked.connect(self.toggle_3d_view)
        self.grid_button.clicked.connect(self.toggle_3d_grid)

        # Connect Signals
        self.cycles_list.cycle_deleted.connect(self.load_all)
        self.cycles_list.cycle_shifted.connect(self.load_all)
        self.cycles_list.cycle_moved.connect(self.cycle_moved)
        self.cycles_list.cycle_dropped.connect(self.load_all) # selects the dropped cycle
        self.xy_visualization.scaleChanged.connect(self.xz_visualization.scaleView)
        self.xz_visualization.scaleChanged.connect(self.xy_visualization.scaleView)
        self.xy_visualization.hScrollChanged.connect(self.xz_visualization.setHScroll)
        self.xz_visualization.hScrollChanged.connect(self.xy_visualization.setHScroll)
        self.xy_visualization.cycleClicked.connect(self.load_all)
        self.xz_visualization.cycleClicked.connect(self.load_all)
        # Load Page
        self.load_all()

    ################################################################################################################
    ############################### Actions
    ################################################################################################################

    def load_all(self, cycle_index = 9999):
        self.cycles_list.update()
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
        self.program_label.setText(self.handler.active_program.name)

    def update_visualization(self):
        self.handler.active_program.sync_stock(self.library)
        self.xy_visualization.update_visu(self.handler, self.library)
        self.xz_visualization.update_visu(self.handler, self.library)
        if self.visu_stack.currentWidget() is self.view_3d: # carving is only worth it while it is visible
            self.view_3d.update_visu(self.handler, self.library)

    def toggle_3d_view(self):
        show_3d = self.visu_stack.currentWidget() is not self.view_3d
        self.visu_stack.setCurrentWidget(self.view_3d if show_3d else self.visu_stack.widget(0))
        self.view_3d_button.setText("2D View" if show_3d else "3D View")
        self.grid_button.setVisible(show_3d)
        self.update_visualization()

    def toggle_3d_grid(self):
        show_grid = not self.view_3d.grid.visible()
        self.view_3d.set_grid_visible(show_grid)
        self.grid_button.setText("Hide Grid" if show_grid else "Show Grid")

    def add_button_clicked(self):
        self.show_add_menu(other=False)

    def add_other_clicked(self):
        self.show_add_menu(other=True)

    def show_add_menu(self, other):
        # "Add Cycle" lists the machining cycles, "Add Other" the cycles with Cycle.other set (tool change, G-code)
        menu = QMenu()
        action_map = {}
        for subclass in Cycle.__subclasses__():
            if subclass.pinned or subclass.other != other:
                continue
            if subclass.pattern:
                # a pattern repeats another cycle, the submenu asks which one
                submenu = menu.addMenu(subclass.name)
                for inner in subclass.inner_classes():
                    action_map[submenu.addAction(inner.name)] = subclass, partial(subclass, inner_class=inner)
                continue
            action_map[menu.addAction(subclass.name)] = subclass, subclass
        selected_action = menu.exec(QCursor.pos())
        if selected_action:
            subclass, create_cycle = action_map[selected_action]
            if subclass.tool_params and not self.library.tools:
                QMessageBox.information(self, subclass.name, "There are no tools yet. "
                                        "Define a tool first with \"Define Tools\".")
                return
            self.handler.add_cycle(create_cycle)
            for key in subclass.tool_params:
                # only existing tools: start with the first tool if the default number doesn't exist
                if self.library.get(int(self.handler.active_cycle.params[key][1])) is None:
                    self.handler.update_parameter(key, self.library.tools[0].number)
            self.load_all(self.handler.active_cycle_index)

    def modify_program_clicked(self):
        menu = QMenu()
        action_shift = menu.addAction("Shift all Cycles")
        action_rotate = menu.addAction("Rotate all Cycles")
        action = menu.exec(QCursor.pos())
        if action == action_shift:
            shift_values = self.handler.show_shift_menu()
            self.handler.shift_all_cycles(shift_values)
            self.load_all()
        if action == action_rotate:
            if not all(cycle.rotatable() for cycle in self.handler.active_program.program_array):
                QMessageBox.information(self, "Rotate all Cycles", "The program contains a grid pattern or a Rotate Axes. "
                                        "A grid always runs along X and Y and the angles of the axes don't turn with "
                                        "the program, so it can't be rotated.")
                return
            rotate_values = self.handler.show_rotate_menu()
            self.handler.rotate_all_cycles(rotate_values)
            self.load_all()

    def cycle_selected_clicked(self):
        row = self.cycles_list.currentRow()
        self.load_all(row)

    def save_program_clicked(self):
        self.handler.active_program.save()

    def load_program_clicked(self):
        gcodes_dir = os.path.join(os.path.dirname(__file__), "../Gcodes")
        gcodes_dir = os.path.abspath(gcodes_dir)
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Open G-Code File",
            gcodes_dir,  # 👈 default directory
            "G-Code Files (*.gcode);;All Files (*)"
        )
        if not file_name:
            return # dialog cancelled
        self.handler.load_program(file_name)
        self.load_all()

    def create_program_clicked(self):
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

        self.handler.active_program = Program(file_name)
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
            elif key in cycle.bool_params:
                widget = ParameterCheckboxWidget(para[key][0])
                widget.input.setChecked(bool(para[key][1]))
                widget.input.toggled.connect(lambda checked, k=key: self.parameter_changed(k, float(checked)))
            else:
                widget = ParameterItemWidget(para[key][0], para[key][1])
                widget.input.textChanged.connect(
                    lambda value, k=key: self.parameter_changed(k, value)
                )
            item.setSizeHint(widget.sizeHint())  # make sure the row fits
            self.param_list.addItem(item)
            self.param_list.setItemWidget(item, widget)
            widget.input.focused.connect(lambda k=key: self.show_parameter_hint(k))
            self.parameter_widgets[key] = widget
        self.show_cycle_hint()

    def parameter_changed(self, key, value):
        if not isinstance(self.handler.active_cycle.params[key][1], str):
            try:
                value = float(value)
            except ValueError:
                return # incomplete input like "" or "-", keep the last value
        self.handler.update_parameter(key, value)
        # some cycles show a parameter in their name, e.g. "Tool Change: T2"
        self.cycles_list.item(self.handler.active_cycle_index).setText(self.active_label())
        self.param_label.setText(self.active_label())
        self.refresh_parameter_inputs(key)
        self.cycles_list.mark_errors() # a tool change also changes the errors of the following cycles
        self.update_visualization()
        if self.hint_key is not None:
            self.show_parameter_hint(self.hint_key) # hints can contain values calculated from the parameters
        else:
            self.show_cycle_hint()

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
            widget.input.blockSignals(True)
            if key in cycle.bool_params:
                widget.input.setChecked(bool(cycle.params[key][1]))
            elif changed_key in cycle.bool_params:
                widget.input.setText(str(cycle.params[key][1]))
            widget.input.blockSignals(False)

    def cycle_errors(self):
        return self.handler.active_program.errors(self.handler.active_cycle_index, self.library)

    def show_hint(self, text, error = ""):
        self.hint_key = None
        self.hint_label.setText(text, error)

    def show_cycle_hint(self):
        # description of the selected cycle, its errors in red above it
        cycle = self.handler.active_cycle
        errors = self.cycle_errors()
        error = ("Error: " + " ".join(error.text for error in errors)) if errors else ""
        self.show_hint(cycle.name + ": " + cycle.description, error)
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
        text = cycle.hint(key) or cycle.params[key][0]
        errors = self.cycle_errors()
        error = " ".join(error.text for error in errors if error.key == key)
        self.hint_label.setText(text, ("Error: " + error) if error else "")
        self.hint_key = key
        self.mark_error_parameters(errors)

    def cycle_moved(self):
        self.handler.update_active_cycle_index()
        self.cycles_list.setCurrentRow(self.handler.active_cycle_index)
        self.param_label.setText(self.active_label())

    ################################################################################################################
    ############################### Add functionality to Buttons etc.
    ################################################################################################################


