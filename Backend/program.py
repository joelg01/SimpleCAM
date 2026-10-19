import os
from pprint import pprint

from Backend.cycle import Cycle
from Backend.Cycles.cycleCustomGcode import CycleCustomGcode


class Program:
    def __init__(self, filepath ="default.gcode"):
        super().__init__()
        self.program_array = []
        self.file_path = filepath
        self.file_name = os.path.basename(self.file_path)
        self.name = self.file_name.removesuffix(".gcode")
        self.load()

    def save(self):
        lines = ["# " + os.path.basename(self.file_path)]
        lines += [cycle.create_gcode() for cycle in self.program_array]
        lines += ["# End of Program", "Resting_Position"]
        with open(self.file_path, "w") as f:
            f.write("\n".join(lines))

    def load(self):
        if not os.path.exists(self.file_path):
            return # new program, file is created on save
        cycle_classes = {subclass.code: subclass for subclass in Cycle.__subclasses__()}
        with open(self.file_path) as f:
            lines = f.read().splitlines()
        for line in lines:
            line = line.strip()
            if line == "# End of Program":
                break
            if line == "" or line.startswith("#"):
                continue
            if line == "Resting_Position":
                continue # written by save() at the end, older files have it without "# End of Program"
            code = line.split()[0]
            if code in cycle_classes:
                self.program_array.append(cycle_classes[code](line))
            else:
                self.program_array.append(CycleCustomGcode(line))

