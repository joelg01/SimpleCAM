import os
from pprint import pprint

from Backend.cycle import Cycle


class Program:
    def __init__(self, filepath ="default.gcode"):
        super().__init__()
        self.program_array = []
        self.file_path = filepath
        self.file_name = os.path.basename(self.file_path)
        self.name = self.file_name.removesuffix(".gcode")
        self.load()

    def save(self):
        with open(self.file_path, "w") as f:
            f.write("# " + os.path.basename(self.file_path))
        for cycle in self.program_array:
            gcode = cycle.create_gcode()
            with open(self.file_path, "a") as f:
                f.write("\n")
                f.write(gcode)
        with open(self.file_path, "a") as f:
            f.write("\n")
            f.write("# End of Program")
            f.write("\n")
            f.write("Resting_Position")

    def load(self):
        if not os.path.exists(self.file_path):
            return # new program, file is created on save
        with open(self.file_path) as f:
            text = f.read()
            lines = text.splitlines()
            for line in lines:
                if line == "# End of Program":
                    break
                if line[0] == "#":
                    continue

                parts = line.split()
                pprint(parts)
                for subclass in Cycle.__subclasses__():
                    if subclass.code == parts[0]:
                        self.program_array.append(subclass(line))

