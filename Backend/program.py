import os

from Backend.cycle import Cycle
from Backend.cyclehelper import TOOL_RADIUS
from Backend.Cycles.cycleCustomGcode import CycleCustomGcode


class Program:
    def __init__(self, filepath ="default.gcode"):
        super().__init__()
        self.program_array = []
        self.file_path = filepath
        self.file_name = os.path.basename(self.file_path)
        self.name = self.file_name.removesuffix(".gcode")
        self.load()

    def active_tool(self, index):
        # tool number selected by the last tool change up to cycle "index", None without a tool change
        tool_number = None
        for cycle in self.program_array[:index + 1]:
            tool_number = cycle.tool_after(tool_number)
        return tool_number

    def library_tool(self, index, library):
        # Tool of the library that is active at cycle "index", None without a tool change or if it isn't in the library
        tool_number = self.active_tool(index)
        return library.get(tool_number) if tool_number is not None else None

    def tool_radius(self, index, library):
        # radius of the active tool at cycle "index", the default radius if it isn't in the tool library
        tool = self.library_tool(index, library)
        if tool is None:
            return TOOL_RADIUS
        return tool.values["diameter"] / 2

    def errors(self, index, library):
        # errors that would abort the program on the machine at cycle "index", checked with its active tool
        try:
            return self.program_array[index].errors(self.library_tool(index, library))
        except (KeyError, ValueError, TypeError):
            return [] # parameter missing or not a number (written by hand), the machine will tell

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

