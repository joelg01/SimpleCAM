from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QHBoxLayout, QPushButton, QSplitter, QStackedWidget, QVBoxLayout

from Backend.i18n import tr
from Backend.machineKinematics import MachineKinematics
from Backend.materialRemoval import MaterialRemoval, supported
from Backend.simulation import Timeline
from Frontend import appSettings
from Frontend.colors import Colors, tab_style
from Frontend.CustomElements.XYVisualizationScene import XYVisualizationScene
from Frontend.CustomElements.XZVisualizationScene import XZVisualizationScene
from Frontend.CustomElements.machineParts import MachineParts
from Frontend.CustomElements.simulationBar import SimulationBar
from Frontend.CustomElements.userLabels import UserBigLabel
from Frontend.CustomElements.userWidgets import UserNoInteractWidget
from Frontend.CustomElements.view3D import TOOL_LENGTH, View3D
from Frontend.CustomElements.visualizationView import VisualizationView

SIMULATION_DELAY = 250 # ms after the last change until the moves are calculated again, not on every step of a drag


class VisualizationPanel(UserNoInteractWidget):
    """
    The box with the views of a program: the top view (XY) above the side view (XZ), or the 3D view, switched by the
    2D / 3D tabs of its header. The program page and the machine page each have one, both show the program of the
    handler. editable: the selected cycle has handles to drag in the 2D views, and the program can be simulated (the
    machine page shows the real tool instead). machine_model: the MachineModel the simulation shows in 3D, None without
    """
    cycleSimulated = Signal(int) # row of the cycle the simulation runs, -1 without one

    def __init__(self, handler, library, title = None, editable = True, machine_model = None):
        super().__init__()
        self.handler = handler
        self.library = library
        self.xy = VisualizationView(scene_class=XYVisualizationScene)
        self.xz = VisualizationView(scene_class=XZVisualizationScene)
        for view in (self.xy, self.xz):
            view.editable = editable
        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(self.xy)
        splitter.addWidget(self.xz)
        # XY 2/3, XZ 1/3 of the height, also after resizing the window
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([2000, 1000])

        # the 2D views or the 3D view, the tabs in the header switch
        self.view_3d = View3D()
        self.machine_model = machine_model
        self.machine_parts = None if machine_model is None else MachineParts(self.view_3d, machine_model)
        self.kinematics = None # of the model with the simulated stock, None while the machine isn't simulated
        self.simulated_state = None # the State shown
        self.stack = QStackedWidget()
        self.stack.addWidget(splitter)
        self.stack.addWidget(self.view_3d)
        # 2D or 3D as two tabs, the active one highlighted (a single button would have to name the other one)
        self.tab_2d = QPushButton("2D")
        self.tab_3d = QPushButton("3D")
        tabs = QButtonGroup(self)
        for tab in (self.tab_2d, self.tab_3d):
            tab.setCheckable(True)
            tab.setFixedWidth(50)
            tab.setStyleSheet(tab_style())
            tabs.addButton(tab)
        self.grid_box = QCheckBox(tr("Grid"))
        self.grid_box.setToolTip(tr("Ticked: the 3D view shows the grid and the axes"))
        # the views show the cycles up to the selected one (stepping through the program) or all of them
        # a checkbox, its tick shows the state (a button would have to name the other one)
        self.show_all_box = QCheckBox(tr("Show all cycles"))
        self.show_all_box.setToolTip(tr("Ticked: the views show the whole program. "
                                        "Not ticked: only the cycles up to the selected one, to step through the program"))
        for box in (self.show_all_box, self.grid_box):
            box.setStyleSheet(f"QCheckBox {{ background-color: {Colors.background_button}; color: {Colors.text}; "
                              f"font-weight: bold; padding: 0px 8px; }}")
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(0)
        header.addWidget(UserBigLabel(title or tr("Visualization")))
        # the simulation: its player below the views, the moves and the tool in them
        self.simulate_button = QPushButton(tr("Simulate"))
        self.simulate_button.setCheckable(True)
        self.simulate_button.setStyleSheet(tab_style() + "QPushButton { padding: 3px 10px; }")
        self.simulate_button.setToolTip(tr("Shows the moves of the program and plays them"))
        self.simulate_button.setVisible(editable)
        self.simulation = SimulationBar()
        self.simulation.hide()
        self.simulated_program = None # the Program its moves are from
        self.simulated_row = -1 # the cycle it runs
        self.simulated_moves = None # the Timeline, and the stock block it cuts
        self.simulated_stock = None
        self.simulation_timer = QTimer(self)
        self.simulation_timer.setSingleShot(True)
        self.simulation_timer.setInterval(SIMULATION_DELAY)
        self.simulation_timer.timeout.connect(self.calculate_simulation)
        header.addWidget(self.simulate_button)
        header.addWidget(self.grid_box)
        header.addWidget(self.show_all_box)
        header.addWidget(self.tab_2d)
        header.addWidget(self.tab_3d)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addLayout(header)
        box.addWidget(self.stack, 1)
        box.addWidget(self.simulation)

        # zoom and horizontal position are the same in both 2D views, X stays aligned
        self.xy.scaleChanged.connect(self.xz.scaleView)
        self.xz.scaleChanged.connect(self.xy.scaleView)
        self.xy.hScrollChanged.connect(self.xz.setHScroll)
        self.xz.hScrollChanged.connect(self.xy.setHScroll)
        # the defaults of the settings page, set before the signals are connected (the program isn't drawn yet)
        show_3d = appSettings.saved_view() == "3d"
        (self.tab_3d if show_3d else self.tab_2d).setChecked(True)
        self.stack.setCurrentIndex(1 if show_3d else 0)
        self.grid_box.setVisible(show_3d) # only for the 3D view
        self.grid_box.setChecked(appSettings.saved_grid())
        self.view_3d.set_grid_visible(self.grid_box.isChecked())
        self.tab_3d.toggled.connect(self.set_3d_view)
        self.grid_box.toggled.connect(self.view_3d.set_grid_visible)
        self.show_all_box.toggled.connect(self.set_show_all)
        self.simulate_button.toggled.connect(self.set_simulating)
        self.simulation.stateChanged.connect(self.show_simulation_state)
        self.simulation.machineToggled.connect(self.update_machine)
        for view in (self.xy, self.xz, self.view_3d):
            self.simulation.pathToggled.connect(view.set_path_visible)

    def views_2d(self):
        return self.xy, self.xz

    def showEvent(self, event):
        # "Show all cycles" is shared by both pages, the other one may have changed it
        super().showEvent(event)
        self.show_all_box.blockSignals(True)
        self.show_all_box.setChecked(self.handler.show_all_cycles)
        self.show_all_box.blockSignals(False)

    def refresh(self):
        # draws the program again, the 3D view only while it is shown (carving takes time)
        self.handler.active_program.sync_stock(self.library, self.handler.machine_model)
        self.xy.update_visu(self.handler, self.library)
        self.xz.update_visu(self.handler, self.library)
        if self.simulating():
            if self.simulated_program is not self.handler.active_program:
                self.calculate_simulation() # another program, its moves right away
            else:
                self.simulation_timer.start()
        self.refresh_3d()

    def refresh_3d(self):
        # while simulating the 3D view cuts the stock itself (MaterialRemoval). Where that isn't possible, with
        # too many directions, it shows the part as it is after the running cycle, so that its moves aren't hidden in the stock
        if self.stack.currentWidget() is self.view_3d:
            last = None
            if self.simulating() and 0 <= self.simulated_row < len(self.handler.active_program.program_array):
                last = self.simulated_row
            self.view_3d.update_visu(self.handler, self.library, last)

    ############################### simulation

    def simulating(self):
        return self.simulate_button.isChecked()

    def set_simulating(self, simulating):
        self.simulation.setVisible(simulating)
        for view in (self.xy, self.xz):
            view.tool_hint = tr("Simulated tool") if simulating else tr("Tool of the machine")
        if simulating:
            self.calculate_simulation()
            return
        self.simulation_timer.stop()
        self.simulated_program = self.simulated_moves = None # it starts at the beginning the next time
        self.view_3d.set_removal(None)
        for view in (self.xy, self.xz, self.view_3d):
            view.set_timeline(None)
        self.show_simulation_state(None)
        self.update_machine()

    def calculate_simulation(self):
        self.simulation_timer.stop()
        program = self.handler.active_program
        timeline = Timeline(program, self.library)
        stock = program.stock_block(program.cuts(self.library))
        restart = program is not self.simulated_program
        if not restart and timeline.same_moves(self.simulated_moves) and (
                stock is self.simulated_stock or stock is not None and stock.same_block(self.simulated_stock)):
            self.update_machine() # the model may have changed
            return # e.g. only another cycle selected, the stock stays cut
        self.simulated_program, self.simulated_moves, self.simulated_stock = program, timeline, stock
        for view in (self.xy, self.xz, self.view_3d):
            view.set_timeline(timeline)
        cuts = stock is not None and supported(timeline)
        self.view_3d.set_removal(MaterialRemoval(timeline, stock) if cuts else None)
        self.refresh_3d() # shows the cut stock or the finished shapes, whichever it was before

        def color(row):
            # a pattern in the color of the cycle it repeats, like its icon
            cycle = program.program_array[row]
            return (cycle.inner if cycle.pattern else cycle).color

        self.simulation.set_timeline(timeline, program.label, color, restart)
        self.update_machine()

    def update_machine(self):
        # the machine model for the simulated moves, after a change of them, of the model or of its checkbox
        parts = self.machine_parts is not None and bool(self.machine_model.parts)
        self.simulation.set_machine_available(parts)
        self.kinematics = None
        if self.simulating() and parts and self.simulation.machine_box.isChecked() and self.simulated_moves is not None:
            self.kinematics = MachineKinematics(self.machine_model, self.simulated_program.stock_cycle.datum())
            if self.kinematics.problem is None:
                program = self.simulated_program
                self.simulation.set_machine_errors([(program.label(row), reason) for row, reason
                                                    in self.kinematics.check(self.simulated_moves)])
        self.show_machine()

    def show_machine(self):
        # the machine at the time of the simulation
        state, kinematics = self.simulated_state, self.kinematics
        pose = None
        if kinematics is not None and kinematics.problem is None:
            # without moves the spindle waits above the zero, so that the part can be placed
            pose = kinematics.rest() if state is None else kinematics.pose(state.part, state.run)
        if kinematics is None:
            self.simulation.show_machine_position(None)
        elif kinematics.problem is not None:
            self.simulation.show_machine_position({}, [], kinematics.problem)
        elif pose is not None:
            self.simulation.show_machine_position(pose.values, kinematics.past_travel(pose.values),
                                                  "" if state is None or kinematics.can_turn(state.run) else
                                                  tr("the rotary axes of the machine model can't turn like this"))
        else:
            self.simulation.show_machine_position({})
        if self.stack.currentWidget() is not self.view_3d and pose is not None:
            return # its files are read when the 3D view is shown
        if pose is not None:
            self.machine_parts.load()
        # with the machine the tool reaches up to the spindle
        self.view_3d.tool_length = state.run.length if pose is not None and state is not None and state.run.length > 0 else TOOL_LENGTH
        self.view_3d.set_machine(pose)
        self.view_3d.set_tool(None if state is None else (state.part, state.axis, state.radius))

    def show_simulation_state(self, state):
        # the State of the Timeline in all views, None: no tool and no running cycle
        self.simulated_state = state
        self.set_tool(None if state is None else (state.part, state.axis, state.radius))
        for view in (self.xy, self.xz, self.view_3d):
            view.set_simulation_state(state)
        if self.kinematics is not None:
            self.show_machine()
        row = -1 if state is None else state.row
        if row != self.simulated_row:
            self.simulated_row = row
            self.cycleSimulated.emit(row)
            self.refresh_3d()

    def set_3d_view(self, show_3d):
        self.stack.setCurrentWidget(self.view_3d if show_3d else self.stack.widget(0))
        self.grid_box.setVisible(show_3d)
        self.refresh()
        if show_3d and self.kinematics is not None:
            self.show_machine()

    def set_show_all(self, show_all):
        self.handler.show_all_cycles = show_all
        self.refresh()

    def set_tool(self, tool):
        # the machine's tool in all views, (tip on the part, axis, radius) or None
        for view in (self.xy, self.xz, self.view_3d):
            view.set_tool(tool)

    def set_preview(self, preview):
        # a cycle that isn't in the program, (cycle, tool radius) or None, in the 2D views
        for view in (self.xy, self.xz):
            view.set_preview(preview)

    def set_highlighted(self, index):
        for view in (self.xy, self.xz, self.view_3d):
            view.set_highlighted(index)
