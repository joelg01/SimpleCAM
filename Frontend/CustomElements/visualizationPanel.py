import os
import pickle
import subprocess
import sys
import threading

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QButtonGroup, QCheckBox, QHBoxLayout, QPushButton, QSplitter, QStackedWidget, QVBoxLayout

from Backend import collisions, i18n, materialRemoval
from Backend.i18n import tr
from Backend.machineKinematics import MachineKinematics
from Backend.materialRemoval import MaterialRemoval, supported
from Backend.partCheck import is_part
from Backend.rotaryFrame import IDENTITY
from Backend.simulation import Timeline
from Frontend import appSettings
from Frontend.colors import Colors, tab_style
from Frontend.CustomElements.XYVisualizationScene import XYVisualizationScene
from Frontend.CustomElements.XZVisualizationScene import XZVisualizationScene
from Frontend.CustomElements.contourBar import ContourBar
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
    machine page shows the real tool instead). machine_model: the MachineModel shown in 3D, at the time of the simulation
    or, on the machine page, at the position of the real machine. None without
    """
    cycleSimulated = Signal(int) # row of the cycle the simulation runs, -1 without one
    collisionsFound = Signal(str, int, object) # from the thread that waits for a check: its kind, its number, the Collisions
    kernels_loading = False # the compiled code that cuts the stock is loaded when a simulation starts the first time

    def __init__(self, handler, library, title = None, editable = True, machine_model = None):
        super().__init__()
        self.handler = handler
        self.editable = editable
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
        self.view_3d.editable = editable
        self.machine_model = machine_model
        self.machine_parts = None if machine_model is None else MachineParts(self.view_3d, machine_model)
        self.kinematics = None # of the model with the simulated stock, None while the machine isn't simulated
        self.simulated_state = None # the State shown
        self.live = None # (ToolPosition, tool radius) of the real machine, None while it isn't known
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
        # the machine model on the machine page, the simulation has its own checkbox in the player
        self.machine_box = QCheckBox(tr("Machine"))
        self.machine_box.setChecked(appSettings.saved_machine())
        self.machine_box.hide() # until there is a model
        # the 2D views in the program coordinates of the selected cycle when the axes are turned there. A drawing turns it
        # on, so that its contours aren't distorted, until the user unticks it
        self.plane_box = QCheckBox(tr("Plane View"))
        self.plane_box.setToolTip(tr("Ticked: the 2D views show the part in the tilted plane of the selected cycle, XY looks "
                                     "along the tool. Not ticked: along the axes of the part"))
        self.plane_box.hide()
        self.plane_auto = True
        self.view_frame = IDENTITY # the Frame the 2D views show the part in
        # the finished part of a STEP import, which the 3D view else only shows while the import is selected
        self.part_box = QCheckBox(tr("Part"))
        self.part_box.setToolTip(tr("Ticked: the 3D view shows the finished part of a STEP import for all cycles and in the "
                                    "simulation. Not ticked: only while the import is selected"))
        self.part_box.setChecked(appSettings.saved_part())
        self.view_3d.part_always = self.part_box.isChecked()
        self.part_box.hide() # until the program has a part
        for box in (self.show_all_box, self.grid_box, self.machine_box, self.plane_box, self.part_box):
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
        self.simulated_operation = 0 # and the operation of it (Program.operation_number)
        self.simulated_stock_cycle = None
        self.simulated_row = -1 # the cycle it runs
        self.simulated_moves = None # the Timeline, and the stock block it cuts
        self.simulated_stock = None
        self.simulation_timer = QTimer(self)
        self.simulation_timer.setSingleShot(True)
        self.simulation_timer.setInterval(SIMULATION_DELAY)
        self.simulation_timer.timeout.connect(self.calculate_simulation)
        # the collision checks run in processes of their own (Backend/collisionWorker.py), one per kind. A newer check
        # of a kind stops the older one
        self.collision_inputs = {"tool": None, "machine": None} # what the results are for
        self.collision_numbers = {"tool": 0, "machine": 0} # of the newest check of each kind
        self.collision_processes = {} # kind: the process of the running check
        self.collision_results = {"tool": [], "machine": []}
        self.collisions_running = set()
        self.collisionsFound.connect(self.collisions_found)
        QApplication.instance().aboutToQuit.connect(lambda: self.stop_collision_checks())
        header.addWidget(self.simulate_button)
        header.addWidget(self.machine_box)
        header.addWidget(self.plane_box)
        header.addWidget(self.part_box)
        header.addWidget(self.grid_box)
        header.addWidget(self.show_all_box)
        header.addWidget(self.tab_2d)
        header.addWidget(self.tab_3d)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addLayout(header)
        self.contour_bar = ContourBar() # while a drawing is selected
        self.contour_bar.hide()
        box.addWidget(self.contour_bar)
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
        self.part_box.toggled.connect(self.set_part_shown)
        self.show_all_box.toggled.connect(self.set_show_all)
        self.simulate_button.toggled.connect(self.set_simulating)
        self.plane_box.toggled.connect(self.set_plane_view)
        self.simulation.stateChanged.connect(self.show_simulation_state)
        self.machine_box.toggled.connect(appSettings.save_machine)
        self.machine_box.toggled.connect(self.update_live_machine)
        self.simulation.machineToggled.connect(self.update_machine)
        for view in (self.xy, self.xz, self.view_3d):
            self.simulation.pathToggled.connect(view.set_path_visible)

    def views_2d(self):
        return self.xy, self.xz

    def showEvent(self, event):
        # "Show all cycles" and "Part" are shared by both pages, the other one may have changed them
        super().showEvent(event)
        self.show_all_box.blockSignals(True)
        self.show_all_box.setChecked(self.handler.show_all_cycles)
        self.show_all_box.blockSignals(False)
        self.part_box.blockSignals(True)
        self.part_box.setChecked(appSettings.saved_part())
        self.part_box.blockSignals(False)
        self.view_3d.part_always = self.part_box.isChecked()

    def recolor(self):
        # the colors of the settings page, the page draws the program itself again when it is shown
        for view in (self.xy, self.xz, self.view_3d, self.simulation):
            view.recolor()

    def refresh(self):
        # draws the program again, the 3D view only while it is shown (carving takes time)
        self.handler.active_program.sync_stock(self.library, self.handler.machine_model)
        self.refresh_2d()
        if self.simulating():
            if (self.simulated_program is not self.handler.active_program
                    or self.simulated_operation != self.handler.active_program.operation_number(self.handler.active_cycle_index)):
                self.calculate_simulation() # another program or operation, its moves right away
            else:
                self.simulation_timer.start()
        self.refresh_3d()
        if not self.editable:
            self.update_live_machine()

    def refresh_2d(self):
        # the 2D views, and the bar for the contours of a selected drawing
        cycles = self.handler.active_program.program_array
        row = self.handler.active_cycle_index
        cycle = cycles[row] if 0 <= row < len(cycles) else None
        drawing = self.editable and cycle is not None and cycle.reference
        self.contour_bar.setVisible(drawing and not self.simulating())
        if drawing:
            self.contour_bar.show_selection(self.handler.contour_selection())
        if self.stack.currentWidget() is self.view_3d:
            self.view_3d.show_contours(None if self.simulating() else self.handler)
        frame = IDENTITY
        if self.editable and cycle is not None:
            frame = self.handler.active_program.frames()[row]
            if cycle.handle_frame(frame) is not frame:
                frame = IDENTITY # the rotation point itself, dragging it would move the view
        # the moves and the tool of the simulation are drawn along the axes of the part
        possible = frame.turned() and not self.simulating() and self.stack.currentWidget() is not self.view_3d
        self.plane_box.setVisible(possible)
        if possible and (drawing or self.handler.pick_rows is not None) and self.plane_auto and not self.plane_box.isChecked():
            self.plane_box.blockSignals(True)
            self.plane_box.setChecked(True)
            self.plane_box.blockSignals(False)
        view_frame = frame if possible and self.plane_box.isChecked() else IDENTITY
        old, self.view_frame = self.view_frame, view_frame
        for view in self.views_2d():
            view.update_visu(self.handler, self.library, view_frame)
        if (old.a, old.b, old.c) != (view_frame.a, view_frame.b, view_frame.c):
            # the same place in the middle: the zero of the plane, where the drawing usually is
            center = view_frame.to_program((frame if frame.turned() else old).point)
            self.xy.centerOn(center[0], -center[1])
            self.xz.centerOn(center[0], -center[2])

    def show_for_picking(self):
        # the views without the simulation, to choose a contour in them
        self.simulate_button.setChecked(False)
        self.refresh_2d()
        self.refresh_3d()

    def set_plane_view(self, checked):
        self.plane_auto = checked
        self.refresh_2d()

    def refresh_3d(self):
        # while simulating the 3D view cuts the stock itself (MaterialRemoval). Where that isn't possible, with
        # too many directions, it shows the part as it is after the running cycle, so that its moves aren't hidden in the stock
        show_3d = self.stack.currentWidget() is self.view_3d
        self.part_box.setVisible(show_3d and any(
                is_part(self.handler.active_program.program_array[row]) for row in self.handler.operation()))
        if show_3d:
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
            self.refresh_2d() # without the plane view
            self.calculate_simulation()
            if not VisualizationPanel.kernels_loading: # until they are there the stock is cut without them
                VisualizationPanel.kernels_loading = True
                threading.Thread(target=materialRemoval.load_kernels, daemon=True).start()
            return
        self.simulation_timer.stop()
        self.simulated_program = self.simulated_moves = None # it starts at the beginning the next time
        self.stop_collision_checks()
        self.view_3d.set_removal(None)
        for view in (self.xy, self.xz, self.view_3d):
            view.set_timeline(None)
        self.show_simulation_state(None)
        self.update_machine()
        self.refresh_2d()

    def calculate_simulation(self):
        self.simulation_timer.stop()
        program = self.handler.active_program
        operation = self.handler.operation()
        number = program.operation_number(operation.start)
        timeline = Timeline(program, self.library, operation.start)
        stock = program.stock_block(operation.start, program.cuts(self.library, operation))
        self.simulated_stock_cycle = program.stock_at(operation.start)
        restart = program is not self.simulated_program or number != self.simulated_operation
        if not restart and timeline.same_moves(self.simulated_moves) and (
                stock is self.simulated_stock or stock is not None and stock.same_block(self.simulated_stock)):
            self.update_machine() # the model may have changed
            return # e.g. only another cycle selected, the stock stays cut
        self.simulated_operation = number
        self.simulated_program, self.simulated_moves, self.simulated_stock = program, timeline, stock
        for view in (self.xy, self.xz, self.view_3d):
            view.set_timeline(timeline)
        cuts = stock is not None and supported(timeline)
        self.view_3d.set_removal(MaterialRemoval(timeline, stock) if cuts else None)
        self.refresh_3d() # shows the cut stock or the finished shapes, whichever it was before

        self.simulation.set_timeline(timeline, program.label, lambda row: program.program_array[row].color, restart)
        self.update_machine()

    def update_machine(self):
        # the machine model for the simulated moves, after a change of them, of the model or of its checkbox
        parts = self.machine_parts is not None and bool(self.machine_model.parts)
        self.simulation.set_machine_available(parts)
        self.kinematics = None
        if self.simulating() and parts and self.simulation.machine_box.isChecked() and self.simulated_moves is not None:
            self.kinematics = MachineKinematics(self.machine_model, self.simulated_stock_cycle.datum())
            if self.kinematics.problem is None:
                program = self.simulated_program
                errors = dict.fromkeys(self.kinematics.check(self.simulated_moves)) # each once for all copies
                self.simulation.set_machine_errors([(program.label(row), reason) for row, reason in errors])
        self.check_collisions()
        self.show_machine()

    ############################### collisions

    def check_collisions(self):
        # starts the checks whose inputs changed: the tool against the material, the machine model against itself
        moves, stock = self.simulated_moves, self.simulated_stock
        inputs = {"tool": None, "machine": None}
        if self.simulating() and moves is not None and moves.runs and stock is not None:
            if supported(moves):
                inputs["tool"] = (moves, stock)
            kinematics = self.kinematics
            if kinematics is not None and kinematics.problem is None and collisions.available():
                inputs["machine"] = (moves, stock, self.machine_model.text(), tuple(kinematics.zero.tolist()))
        for kind, new in inputs.items():
            old = self.collision_inputs[kind]
            if new is not None and old is not None and all(a is b or a == b for a, b in zip(new, old)):
                continue # the same as before, the results stay
            self.collision_inputs[kind] = new
            self.stop_collision_check(kind)
            self.collision_results[kind] = []
            if new is None:
                continue
            if kind == "tool":
                arguments = (collisions.moves(moves), stock)
            else:
                arguments = (self.kinematics, stock, collisions.moves(moves))
            data = pickle.dumps((i18n.language(), kind, arguments))
            root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            process = subprocess.Popen([sys.executable, "-m", "Backend.collisionWorker"], cwd=root, stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.collision_processes[kind] = process
            self.collisions_running.add(kind)
            threading.Thread(target=self.wait_for_collisions, args=(kind, self.collision_numbers[kind], process, data),
                             daemon=True).start()
        self.show_collisions()

    def wait_for_collisions(self, kind, number, process, data):
        # in a thread, it only waits for the process
        try:
            output, errors = process.communicate(data)
        except OSError:
            return # killed by a newer check
        if number != self.collision_numbers[kind]:
            return
        try:
            result = pickle.loads(output) if process.returncode == 0 else None
        except (pickle.UnpicklingError, EOFError, AttributeError, ImportError):
            result = None
        if result is None:
            print(errors.decode(errors="replace"), file=sys.stderr)
            result = [] # the player doesn't wait for it forever
        self.collisionsFound.emit(kind, number, result)

    def stop_collision_check(self, kind):
        self.collision_numbers[kind] += 1
        self.collisions_running.discard(kind)
        process = self.collision_processes.pop(kind, None)
        if process is not None and process.poll() is None:
            process.kill()

    def collisions_found(self, kind, number, result):
        if number != self.collision_numbers[kind]:
            return # an older check
        self.collision_results[kind] = result
        self.collisions_running.discard(kind)
        self.show_collisions()

    def stop_collision_checks(self):
        for kind in self.collision_numbers:
            self.stop_collision_check(kind)
            self.collision_inputs[kind] = None
            self.collision_results[kind] = []
        self.simulation.set_collisions([], False)

    def show_collisions(self):
        found = sorted(self.collision_results["tool"] + self.collision_results["machine"], key=lambda c: c.start)
        self.simulation.set_collisions(found, bool(self.collisions_running))
        if self.kinematics is not None:
            self.show_machine()
        else:
            self.show_tool_collision()

    def show_tool_collision(self):
        # the tool red while it collides
        active = self.simulation.active_collisions()
        self.view_3d.set_tool_crashed(any(collisions.TOOL_ID in collision.parts for collision in active))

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
        # the parts that collide now in red
        self.view_3d.crashed = {id for collision in self.simulation.active_collisions() for id in collision.parts}
        self.view_3d.set_machine(pose)
        self.view_3d.set_tool(None if state is None else (state.part, state.axis, state.radius))
        self.show_tool_collision()

    def show_simulation_state(self, state):
        # the State of the Timeline in all views, None: no tool and no running cycle
        if not self.simulating():
            state = None # the player still reports one when its collisions are cleared
        self.simulated_state = state
        self.set_tool(None if state is None else (state.part, state.axis, state.radius))
        for view in (self.xy, self.xz, self.view_3d):
            view.set_simulation_state(state)
        if self.kinematics is not None:
            self.show_machine()
        else:
            self.show_tool_collision()
        row = -1 if state is None else state.row
        if row != self.simulated_row:
            self.simulated_row = row
            self.cycleSimulated.emit(row)
            self.refresh_3d()

    ############################### the real machine

    def set_live(self, live):
        # the (ToolPosition, tool radius) of the real machine, None while it isn't known
        self.live = live
        self.set_tool(None if live is None else (live[0].part, live[0].axis, live[1]))
        if self.isVisible():
            self.show_live_machine()

    def update_live_machine(self):
        # after a change of the model (its editor is another page), of its checkbox or of the view
        parts = self.machine_parts is not None and bool(self.machine_model.parts)
        show_3d = self.stack.currentWidget() is self.view_3d
        self.machine_box.setVisible(parts and show_3d)
        self.kinematics = None
        if parts and show_3d:
            kinematics = MachineKinematics(self.machine_model, (0, 0, 0)) # the machine gives the zero
            self.machine_box.setEnabled(kinematics.problem is None)
            self.machine_box.setToolTip(kinematics.problem or
                                        tr("Ticked: the 3D view shows the machine model at the position of the machine, "
                                           "with the part at its active work zero"))
            if kinematics.problem is None and self.machine_box.isChecked():
                self.machine_parts.load()
                self.kinematics = kinematics
        self.show_live_machine()

    def show_live_machine(self):
        pose = None
        if self.kinematics is not None and self.live is not None:
            position = self.live[0]
            self.kinematics.set_machine_zero(position.zero)
            pose = self.kinematics.pose_at((position.frame.a, position.frame.b, position.frame.c), position.machine)
        # with the machine the tool reaches up to the spindle
        self.view_3d.tool_length = self.live[0].length if pose is not None and self.live[0].length > 0 else TOOL_LENGTH
        self.view_3d.set_machine(pose)
        if self.live is not None:
            self.view_3d.set_tool((self.live[0].part, self.live[0].axis, self.live[1]))

    def set_3d_view(self, show_3d):
        self.stack.setCurrentWidget(self.view_3d if show_3d else self.stack.widget(0))
        self.grid_box.setVisible(show_3d)
        self.refresh()
        if self.editable and show_3d and self.kinematics is not None:
            self.show_machine()

    def set_part_shown(self, shown):
        appSettings.save_part(shown)
        self.view_3d.part_always = shown
        self.refresh_3d()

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
        # the cycle under the mouse, a pattern with the cycles in it, -1 for none
        program = self.handler.active_program
        rows = frozenset(program.block_rows([index]) if 0 <= index < len(program.program_array) else ())
        for view in (self.xy, self.xz, self.view_3d):
            view.set_highlighted(rows)
