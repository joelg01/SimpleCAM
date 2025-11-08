import os
from pprint import pprint

from Backend.cycle import Cycle


class Program:
    def __init__(self, filename = "default.gcode"):
        super().__init__()
        self.program_array = []
        self.file_name = filename
        self.load()

    def save(self):
        with open(self.file_name, "w") as f:
            f.write("# " + os.path.basename(self.file_name))
        for cycle in self.program_array:
            gcode = cycle.create_gcode()
            with open(self.file_name, "a") as f:
                f.write("\n")
                f.write(gcode)
        with open(self.file_name, "a") as f:
            f.write("\n")
            f.write("# End of Program")
            f.write("\n")
            f.write("Resting_Position")

    def load(self):
        with open(self.file_name) as f:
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

