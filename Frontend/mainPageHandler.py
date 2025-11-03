from pprint import pprint

from PySide6.QtWidgets import QFileDialog, QMessageBox

from Backend.cycle import Cycle
from Backend.Cycles.cycleMillLine import CycleMillLine
from Backend.Cycles.cycleMillOpenRectPocket import CycleMillOpenRectPocket
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket
from Backend.program import Program


class MainPageHandler:
    def __init__(self):
        super().__init__()
        self.active_program = Program()
        self.active_cycle = Cycle()
        self.active_cycle_index = 0

    def add_cycle(self, cycle_class):
        index = self.active_cycle_index + 1
        self.active_program.cycle_array.insert(self.active_cycle_index + 1 , cycle_class())
        self.set_active_cycle(index)
        pprint("added cycle to Index: "  +str(index) + " Type: " + self.active_cycle.name)

    def get_active_program(self):
        return self.active_program

    def set_active_cycle (self, index):
        self.active_cycle = self.active_program.cycle_array[index]
        self.active_cycle_index = index
        pprint("set active cycle to Index: "  +str(index) + " Type: " + self.active_cycle.name)
        #pprint(self.active_cycle.params)

    def update_active_cycle_index(self):
        self.active_cycle_index = self.active_program.cycle_array.index(self.active_cycle)

    def update_parameter(self, key, value):
        self.active_cycle.update_parameter(key, value)

    def move_cycle_up(self, index):
        if index > 0:
            cycle = self.active_program.cycle_array.pop(index)
            self.active_program.cycle_array.insert(index - 1, cycle)
        return

    def move_cycle_down(self, index):
        cycle_array = self.active_program.cycle_array
        if index < len(cycle_array):
            cycle = cycle_array.pop(index)
            cycle_array.insert(index + 1, cycle)

    def delete_cycle(self, index):
        self.active_program.cycle_array.pop(index)
        pprint("deleted cycle " + str(index))

    def load_program(self, file_name):
        try:
            self.active_program = Program(file_name)
        except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to open file:\n{e}")
