from Backend.cycle import Cycle
from Backend.Cycles.cycleMillLine import CycleMillLine
from Backend.Cycles.cycleMillOpenRectPocket import CycleMillOpenRectPocket
from Backend.Cycles.cycleMillCircularHole import CycleMillCircularHole
from Backend.program import Program


class MainPageHandler:
    def __init__(self):
        super().__init__()
        self.active_program = Program()

    def add_cycle(self, index):
        cycle_class = Cycle.__subclasses__()[index]
        self.active_program.cycle_array.append(cycle_class)
        print(self.active_program.cycle_array)

    def get_active_program(self):
        return self.active_program