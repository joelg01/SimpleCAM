import json
import os

from Backend.cycle import Cycle, CycleError, ToolpathError
from Backend.cyclehelper import TOOL_RADIUS
from Backend.Cycles.cycleStock import CycleStock
from Backend.Cycles.cycleResetRotation import CycleResetRotation
from Backend.Cycles.cycleRotateAxes import CycleRotateAxes
from Backend.Cycles.cycleToolChange import CycleToolChange
from Backend.machineKinematics import MachineKinematics
from Backend.rotaryFrame import IDENTITY
from Backend.stock import Stock
from Backend.i18n import tr


EXTENSION = ".json" # program files: the cycles and their parameters, the G-code is only written for the machine
VERSION = 1 # of the program file


class Program:
    def __init__(self, filepath ="default" + EXTENSION, load = True):
        # load False: a new empty program, also if the file exists (it is overwritten on save)
        super().__init__()
        self.program_array = [CycleStock()] # the stock is always the first entry
        self.file_path = filepath
        self.file_name = os.path.basename(self.file_path)
        self.name = os.path.splitext(self.file_name)[0]
        if load:
            self.load()

    @property
    def job_name(self):
        # the file the whole program is uploaded as to the machine
        return self.name + ".gcode"

    @property
    def stock_cycle(self):
        return self.program_array[0]

    def label(self, index):
        # text of a cycle in the list, the cycles are numbered from 1 below the stock
        cycle = self.program_array[index]
        return cycle.name if cycle.pinned else f"{index}: {cycle.name}"

    def sync_stock(self, library, machine_model = None):
        # updates the block the views show, while the size comes from the cycles the parameters show it too
        block = self.stock_block(self.cuts(library))
        self.stock_cycle.block = block
        if self.stock_cycle.auto() and block is not None:
            self.stock_cycle.set_block(block)
        if self.stock_cycle.centered():
            self.stock_cycle.center_datum()
        self.stock_cycle.machine_zero = None
        if machine_model is not None:
            kinematics = MachineKinematics(machine_model, self.stock_cycle.datum())
            if kinematics.problem is None:
                self.stock_cycle.machine_zero = [round(float(value), 3) + 0.0 for value in kinematics.machine_zero()]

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
            errors = cycle.all_errors(self.library_tool(index, library))
        except (KeyError, ValueError, TypeError):
            return [CycleError(tr("A parameter is missing or isn't a number."))] # e.g. written by hand
        if isinstance(cycle, CycleToolChange):
            problem = library.problem(cycle.tool_number(), self.material())
            if problem:
                errors.append(CycleError(problem, "T" if library.get(cycle.tool_number()) is None else None))
        if cycle.pinned and self.material() and library.material(self.material()) is None:
            errors.append(CycleError(tr("The material \"{material}\" is not in the tool database, choose another one "
                                        "or add it on the Materials page (Prepare).").format(material=self.material()),
                                     "MATERIAL"))
        return errors

    def save(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(self.to_data(), indent=2, ensure_ascii=False) + "\n")

    def to_data(self):
        return {"version": VERSION, "stock": self.stock_cycle.to_data()["params"], "cycles": self.cycles_data(self.program_array[1:])}

    @staticmethod
    def cycles_data(cycles):
        return [cycle.to_data() for cycle in cycles]

    @staticmethod
    def cycles_from_data(data):
        return [Cycle.from_data(entry) for entry in data]

    def gcode_text(self, library, rows = None):
        """
        The G-code job of the whole program for the machine, or with rows (sorted indices) a job of only those cycles
        that runs like they do in the program: the tool and the rotary position active before the first of them are
        set first. Turned off cycles are left out. Returns the text and per row the byte offset of its first line in the UTF-8
        text (the machine reports the position in the file it runs)
        """
        lines = ["; " + self.job_name]
        starts = {}
        partial = rows is not None
        rows = [row for row in (rows if partial else range(1, len(self.program_array)))
                if row > 0 and self.program_array[row].enabled]
        if partial and rows:
            lines[0] += f": cycles {self.label(rows[0]).split(':')[0]} to {self.label(rows[-1]).split(':')[0]}"
            lines += self.setup_lines(rows[0], library)
        offset = sum(len(line.encode("utf-8")) + 1 for line in lines)
        for row, entry in zip(rows, self.job_entries(rows, library)):
            text = entry if isinstance(entry, str) else entry.text()
            starts[row] = offset
            lines.append(text)
            offset += len(text.encode("utf-8")) + 1
        lines += ["; End of Program", "Resting_Position"]
        return "\n".join(lines), starts

    def job_entries(self, rows, library):
        """
        Per row the Toolpath of a cycle with moves, else its text. Where two cycles with moves follow each other with
        the same tool and spindle speed, the spindle keeps running between them: the first leaves out the stop, the
        second the spin-up. Anything else in between (a tool change, a rotation, G-code) stops it as before.
        """
        entries = []
        running = None # (tool number, RPM) the last Toolpath ends with, None if the spindle stops
        for row in rows:
            cycle = self.program_array[row]
            tool = self.library_tool(row, library)
            if not cycle.makes_toolpath() or tool is None:
                entries.append(cycle.program_gcode(tool))
                running = None
                continue
            rpm = tool.speed_and_feed()[0]
            keeps = running == (tool.number, rpm)
            try:
                path = cycle.toolpath(tool, rpm if keeps else None)
            except ToolpathError as error:
                entries.append(cycle.error_line(error))
                running = None
                continue
            if keeps:
                entries[-1].keep_spindle = True # only now that this cycle's moves exist
            entries.append(path)
            running = (tool.number, rpm)
        return entries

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
        # per cycle whose lines in the job can't run on the machine: "<label>: <reason>"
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
        with open(self.file_path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or "cycles" not in data:
            raise ValueError(tr("{file} is not a SimpleCAM program").format(file=self.file_name))
        if data.get("version", VERSION) > VERSION:
            raise ValueError(tr("{file} was saved by a newer version of SimpleCAM").format(file=self.file_name))
        self.stock_cycle.set_values(data.get("stock", {}))
        self.program_array += self.cycles_from_data(data["cycles"])
