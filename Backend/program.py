import os

from Backend.cycle import Cycle
from Backend.cyclehelper import TOOL_RADIUS
from Backend.Cycles.cycleCustomGcode import CycleCustomGcode
from Backend.Cycles.cycleStock import CycleStock
from Backend.rotaryFrame import IDENTITY
from Backend.stock import COMMENT_PREFIX, Stock


class Program:
    def __init__(self, filepath ="default.gcode"):
        super().__init__()
        self.program_array = [CycleStock()] # the stock is always the first entry
        self.file_path = filepath
        self.file_name = os.path.basename(self.file_path)
        self.name = self.file_name.removesuffix(".gcode")
        self.load()

    @property
    def stock_cycle(self):
        return self.program_array[0]

    def label(self, index):
        # text of a cycle in the list, the cycles are numbered from 1 below the stock
        cycle = self.program_array[index]
        return cycle.name if cycle.pinned else f"{index}: {cycle.name}"

    def sync_stock(self, library):
        # updates the block the views show, while the size comes from the cycles the parameters show it too
        block = self.stock_block(self.cuts(library))
        self.stock_cycle.block = block
        if self.stock_cycle.auto() and block is not None:
            self.stock_cycle.set_block(block)

    def frames(self):
        # per cycle the rotary position it runs in, all axes are at 0 when the program starts
        frames = []
        frame = IDENTITY
        for cycle in self.program_array:
            try:
                frame = cycle.frame_after(frame)
            except (KeyError, ValueError, TypeError):
                pass # unreadable parameters (written by hand), keep the last position
            frames.append(frame)
        return frames

    def cuts(self, library):
        # per cycle the material it removes, None if it removes nothing or has unreadable parameters (written by hand)
        cuts = []
        for index, (cycle, frame) in enumerate(zip(self.program_array, self.frames())):
            try:
                cut = cycle.cut(self.tool_radius(index, library))
            except (KeyError, ValueError, TypeError):
                cut = None
            cuts.append(None if cut is None else cut._replace(frame=frame))
        return cuts

    def stock_block(self, cuts):
        # the raw material of the 3D view: the defined stock if it is valid, else the block around the cuts (None without any)
        stock = self.stock_cycle.stock()
        return stock if stock is not None and stock.valid() else Stock.from_cuts(cuts)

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

    def save(self, library):
        # library: the tool library, cycles that calculate their moves in the CAM (Mill Profile) need the active tool
        lines = ["# " + os.path.basename(self.file_path)]
        stock = self.stock_cycle.stock()
        if stock is not None:
            lines.append(stock.comment())
        lines += [cycle.program_gcode(self.library_tool(index, library))
                  for index, cycle in enumerate(self.program_array) if index > 0]
        lines += ["# End of Program", "Resting_Position"]
        with open(self.file_path, "w") as f:
            f.write("\n".join(lines))

    def save_warnings(self, library):
        # per cycle whose saved lines can't run on the machine: "<label>: <reason>"
        warnings = []
        for index, cycle in enumerate(self.program_array):
            warning = cycle.save_warning(self.library_tool(index, library))
            if warning:
                warnings.append(f"{self.label(index)}: {warning}")
        return warnings

    def load(self):
        if not os.path.exists(self.file_path):
            return # new program, file is created on save
        with open(self.file_path) as f:
            self.program_array += self.parse_cycles(f.read().splitlines(), self.stock_cycle)

    @staticmethod
    def parse_cycles(lines, stock = None):
        """
        The cycles of program lines, a whole file or a pasted part of one. Stops at "# End of Program", skips comments
        and Resting_Position, gives a stock comment to stock (if there is one). A line without a matching cycle class
        becomes a CycleCustomGcode.
        """
        cycle_classes = {subclass.code: subclass for subclass in Cycle.__subclasses__()}
        cycle_classes.update({subclass.legacy_code: subclass for subclass in Cycle.__subclasses__() if subclass.legacy_code})
        cycles = []
        index = 0
        while index < len(lines):
            line = lines[index].strip()
            index += 1
            if line == "# End of Program":
                break
            if line.startswith(COMMENT_PREFIX):
                if stock is not None:
                    stock.read_comment(line)
                continue
            if line == "" or line.startswith("#"):
                continue
            if line == "Resting_Position":
                continue # written by save() at the end, older files have it without "# End of Program"
            code = line.split()[0]
            block_end = getattr(cycle_classes.get(code), "block_end", None)
            if block_end:
                # a cycle of several lines: everything up to its end line belongs to it
                block = [line]
                while index < len(lines) and lines[index].strip() not in (block_end, "# End of Program"):
                    block.append(lines[index].strip())
                    index += 1
                if index < len(lines) and lines[index].strip() == block_end:
                    index += 1
                line = "\n".join(block)
            try:
                cycles.append(cycle_classes[code](line))
            except (KeyError, ValueError): # no such cycle, or a pattern of a cycle the CAM can't repeat
                cycles.append(CycleCustomGcode(line))
        return cycles
