import copy
from pprint import pprint

from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QFileDialog, QMessageBox, QMenu, QWidgetAction

from Backend.cycle import Cycle
from Backend.Cycles.cycleMillLine import CycleMillLine
from Backend.Cycles.cycleMillOpenRectPocket import CycleMillOpenRectPocket
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket
from Backend.Cycles.cycleMillSlot import CycleMillSlot
from Backend.Cycles.cycleDrillHole import CycleDrillHole
from Backend.Cycles.cycleMillCircularStem import CycleMillCircularStem
from Backend.Cycles.cycleMillHexagonalPocket import CycleMillHexagonalPocket
from Backend.Cycles.cycleCustomGcode import CycleCustomGcode
from Backend.program import Program
from Frontend.CustomElements.userWidgets import ParameterItemWidget, ParameterCheckboxWidget


class MainPageHandler:
    def __init__(self):
        super().__init__()
        self.active_program = Program()
        self.active_cycle = Cycle()
        self.active_cycle_index = -1

    def add_cycle(self, cycle_class):
        index = min(self.active_cycle_index + 1, len(self.active_program.program_array))
        self.active_program.program_array.insert(self.active_cycle_index + 1, cycle_class())
        self.set_active_cycle(index)
        pprint("added cycle to Index: "  +str(index) + " Type: " + self.active_cycle.name)

    def get_active_program(self):
        return self.active_program

    def set_active_cycle (self, index):
        self.active_cycle = self.active_program.program_array[index]
        self.active_cycle_index = index
        pprint("set active cycle to Index: "  +str(index) + " Type: " + self.active_cycle.name)
        #pprint(self.active_cycle.params)

    def update_active_cycle_index(self):
        self.active_cycle_index = self.active_program.program_array.index(self.active_cycle)

    def update_parameter(self, key, value):
        self.active_cycle.update_parameter(key, value)

    def move_cycle_up(self, index):
        if index > 0:
            cycle = self.active_program.program_array.pop(index)
            self.active_program.program_array.insert(index - 1, cycle)
        return

    def move_cycle_down(self, index):
        cycle_array = self.active_program.program_array
        if index < len(cycle_array):
            cycle = cycle_array.pop(index)
            cycle_array.insert(index + 1, cycle)

    def duplicate_cycle(self, index):
        self.active_program.program_array.insert(index + 1, copy.deepcopy(self.active_program.program_array[index]))

    def delete_cycle(self, index):
        self.active_program.program_array.pop(index)
        pprint("deleted cycle " + str(index))

    def show_shift_menu(self):
        menu = QMenu()
        action_x = QWidgetAction(menu)
        widget_x = ParameterItemWidget("Shift in X", 0)
        action_x.setDefaultWidget(widget_x)
        menu.addAction(action_x)
        action_y = QWidgetAction(menu)
        widget_y = ParameterItemWidget("Shift in Y", 0)
        action_y.setDefaultWidget(widget_y)
        menu.addAction(action_y)
        action_z = QWidgetAction(menu)
        widget_z = ParameterItemWidget("Shift in Z", 0)
        action_z.setDefaultWidget(widget_z)
        menu.addAction(action_z)
        ok_action = menu.addAction("OK")

        selected_action = menu.exec(QCursor.pos())
        if selected_action is ok_action:
            x = float(widget_x.input.text())
            y = float(widget_y.input.text())
            z = float(widget_z.input.text())
            print(x, y, z)
            return [x, y, z]
        else:
            print("Menu cancelled")
            return [0, 0, 0]

    def shift_cycle(self, index, val):
        cycle = self.active_program.program_array[index]
        cycle.shift(val[0], val[1], val[2])

    def shift_all_cycles(self, val):
        for cycle in self.active_program.program_array:
            cycle.shift(val[0], val[1], val[2])

    def show_rotate_menu(self):
        menu = QMenu()
        action_aa = QWidgetAction(menu)
        widget_aa = ParameterItemWidget("Rotation Angle", 0)
        action_aa.setDefaultWidget(widget_aa)
        menu.addAction(action_aa)
        action_origin = QWidgetAction(menu)
        widget_origin = ParameterCheckboxWidget("Rotate around Start")
        action_origin.setDefaultWidget(widget_origin)
        menu.addAction(action_origin)
        ok_action = menu.addAction("OK")

        selected_action = menu.exec(QCursor.pos())
        if selected_action is ok_action:
            aa = float(widget_aa.input.text())
            rot_start = bool(widget_origin.input.isChecked())
            print(aa, rot_start)
            return [aa, rot_start]
        else:
            print("Menu cancelled")
            return [0, 0]

    def rotate_cycle(self, index, val):
        cycle = self.active_program.program_array[index]
        cycle.rotate(val[0], val[1])

    def rotate_all_cycles(self, val):
        for cycle in self.active_program.program_array:
            cycle.rotate(val[0], val[1])


    def load_program(self, file_name):
        try:
            self.active_program = Program(file_name)
            self.active_cycle_index = len(self.active_program.program_array) - 1
        except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to open file:\n{e}")
