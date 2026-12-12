import os

from Backend.cycle import Cycle, CycleError, OFF_PREFIX
from Backend.cyclehelper import TOOL_RADIUS
from Backend.Cycles.cycleCustomGcode import CycleCustomGcode
from Backend.Cycles.cycleStock import CycleStock
from Backend.Cycles.cycleResetRotation import CycleResetRotation
from Backend.Cycles.cycleRotateAxes import CycleRotateAxes
from Backend.Cycles.cycleToolChange import CycleToolChange
from Backend.rotaryFrame import IDENTITY
from Backend.stock import COMMENT_PREFIX, MATERIAL_PREFIX, Stock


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
            if not cycle.enabled:
                frames.append(frame) # the machine skips it, the axes stay
                continue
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
            if not cycle.enabled:
                cuts.append(None)
                continue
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
            if cycle.enabled:
                tool_number = cycle.tool_after(tool_number)
        return tool_number

    def material(self):
        # name of the material the program cuts, "" if none is chosen
        return self.stock_cycle.material()

    def library_tool(self, index, library):
        # the Tool active at cycle "index" with its cutting data for the program's material. None without a tool
        # change, or if the library can't give it (library.problem() says why)
        tool_number = self.active_tool(index)
        return library.resolve(tool_number, self.material()) if tool_number is not None else None

    def tool_radius(self, index, library):
        # radius of the active tool at cycle "index" (its cutter, the material doesn't matter), the default radius
        # without a tool change or if the library doesn't know its cutter
        tool_number = self.active_tool(index)
        tool = library.geometry(tool_number) if tool_number is not None else None
        if tool is None:
            return TOOL_RADIUS
        return tool.values["diameter"] / 2

    def errors(self, index, library):
        # errors that would abort the program on the machine at cycle "index", checked with its active tool. A tool
        # change also tells why the library can't give its tool data, the stock a material the library doesn't have
        cycle = self.program_array[index]
        if not cycle.enabled:
            return [] # the machine skips it
        try:
            errors = cycle.errors(self.library_tool(index, library))
        except (KeyError, ValueError, TypeError):
            return [] # parameter missing or not a number (written by hand), the machine will tell
        if isinstance(cycle, CycleToolChange):
            problem = library.problem(cycle.tool_number(), self.material())
            if problem:
                errors.append(CycleError(problem, "T" if library.get(cycle.tool_number()) is None else None))
        if cycle.pinned and self.material() and library.material(self.material()) is None:
            errors.append(CycleError(f"The material \"{self.material()}\" is not in the tool database, choose another "
                                     f"one or add it on the Materials page (Prepare).", "MATERIAL"))
        return errors

    def save(self, library):
        # library: the tool library, cycles that calculate their moves in the CAM (Mill Profile) need the active tool
        text, _ = self.gcode_text(library)
        # UTF-8 like Klipper reads it, names of tools and materials can have umlauts
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write(text)

    def gcode_text(self, library, rows = None):
        """
        The text of the program file, or with rows (sorted indices) a job of only those cycles that runs like they do
        in the program: the tool and the rotary position active before the first of them are set first. Turned off
        cycles are left out of a job. Returns the text and per row the byte offset of its first line in the UTF-8
        text (the machine reports the position in the file it runs)
        """
        lines = ["# " + os.path.basename(self.file_path)]
        starts = {}
        if rows is None:
            stock = self.stock_cycle.stock()
            if stock is not None:
                lines.append(stock.comment())
            material = self.stock_cycle.material_comment()
            if material is not None:
                lines.append(material)
            rows = range(1, len(self.program_array))
        else:
            rows = [row for row in rows if row > 0 and self.program_array[row].enabled]
            if rows:
                lines[0] += f": cycles {self.label(rows[0]).split(':')[0]} to {self.label(rows[-1]).split(':')[0]}"
                lines += self.setup_lines(rows[0], library)
        offset = sum(len(line.encode("utf-8")) + 1 for line in lines)
        for row in rows:
            cycle = self.program_array[row]
            text = cycle.program_gcode(self.library_tool(row, library)) if cycle.enabled else cycle.stored_gcode()
            starts[row] = offset
            lines.append(text)
            offset += len(text.encode("utf-8")) + 1
        lines += ["# End of Program", "Resting_Position"]
        return "\n".join(lines), starts

    def setup_lines(self, row, library):
        # the lines that put the machine into the state the program has before cycle row: its tool (with the tool data)
        # and its rotary position, a reset if the program turned the axes and turned them back
        lines = []
        tool_number = self.active_tool(row - 1)
        if tool_number is not None:
            lines.append(CycleToolChange(f"M6 T{tool_number}").program_gcode(self.library_tool(row - 1, library)))
        frame = self.frames()[row - 1]
        if frame.turned():
            x, y, z = frame.point
            lines.append(f"{CycleRotateAxes.code} A={frame.a:g} B={frame.b:g} C={frame.c:g} X={x:g} Y={y:g} Z={z:g}")
        elif any(cycle.enabled and isinstance(cycle, (CycleRotateAxes, CycleResetRotation))
                 for cycle in self.program_array[1:row]):
            lines.append(CycleResetRotation.code)
        return lines

    def save_warnings(self, library):
        # per cycle whose saved lines can't run on the machine: "<label>: <reason>"
        warnings = []
        for index, cycle in enumerate(self.program_array):
            if not cycle.enabled:
                continue
            warning = cycle.save_warning(self.library_tool(index, library))
            if warning:
                warnings.append(f"{self.label(index)}: {warning}")
        return warnings

    def load(self):
        if not os.path.exists(self.file_path):
            return # new program, file is created on save
        with open(self.file_path, "rb") as f:
            data = f.read()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace") # saved before the programs were written as UTF-8
        self.program_array += self.parse_cycles(text.splitlines(), self.stock_cycle)

    @staticmethod
    def next_code(lines, index):
        # the macro of the next line from index on that isn't blank or a comment, None at the end
        for line in lines[index:]:
            line = line.strip()
            if line and not line.startswith("#"):
                return line.split()[0]
        return None

    @staticmethod
    def parse_cycles(lines, stock = None):
        """
        The cycles of program lines, a whole file or a pasted part of one. Stops at "# End of Program", skips comments
        and Resting_Position, gives a stock comment to stock (if there is one). A line without a matching cycle class
        becomes a CycleCustomGcode. Lines starting with OFF_PREFIX are a turned off cycle.
        """
        lines = [line.strip() for line in lines]
        off = [line.startswith(OFF_PREFIX) for line in lines]
        lines = [line[len(OFF_PREFIX):].strip() if is_off else line for line, is_off in zip(lines, off)]
        cycle_classes = {subclass.code: subclass for subclass in Cycle.__subclasses__()}
        cycle_classes.update({subclass.legacy_code: subclass for subclass in Cycle.__subclasses__() if subclass.legacy_code})
        cycles = []
        index = 0
        while index < len(lines):
            line = lines[index]
            line_off = off[index]
            index += 1
            if line == "# End of Program":
                break
            if line.startswith(COMMENT_PREFIX):
                if stock is not None:
                    stock.read_comment(line)
                continue
            if line.startswith(MATERIAL_PREFIX.strip()):
                if stock is not None:
                    stock.read_material(line)
                continue
            if line == "" or line.startswith("#"):
                continue
            if line == "Resting_Position":
                continue # written by save() at the end, older files have it without "# End of Program"
            code = line.split()[0]
            if code == CycleToolChange.DEFINITION and Program.next_code(lines, index) == CycleToolChange.code:
                continue # the tool data a tool change writes before M6, written again from the library on save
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
                cycle = cycle_classes[code](line)
            except (KeyError, ValueError): # no such cycle, or a pattern of a cycle the CAM can't repeat
                cycle = CycleCustomGcode(line)
            cycle.enabled = not line_off
            cycles.append(cycle)
        return cycles
