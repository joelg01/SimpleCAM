from pprint import pprint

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

    def add_cycle(self, index):
        cycle_class = Cycle.__subclasses__()[index]
        self.active_program.cycle_array.append(cycle_class())
        pprint(self.active_program.cycle_array)

    def get_active_program(self):
        return self.active_program

    def set_active_cycle (self, index):
        self.active_cycle = self.active_program.cycle_array[index]
        pprint(self.active_cycle.params)

    def update_parameter(self, key, value):
        self.active_cycle.update_parameter(key, value)