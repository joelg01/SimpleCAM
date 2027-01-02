import copy
import json
import os
from collections import namedtuple

from Backend.cycle import Cycle, CycleError, ToolpathError
from Backend import partCheck
from Backend.cyclehelper import TOOL_RADIUS
from Backend.Cycles.cycleStock import CycleStock
from Backend.Cycles.cycleResetRotation import CycleResetRotation
from Backend.Cycles.cycleRotateAxes import CycleRotateAxes
from Backend.Cycles.cycleToolChange import CycleToolChange
from Backend.machineKinematics import MachineKinematics
from Backend.profilePath import PathError
from Backend.rotaryFrame import IDENTITY
from Backend.stock import Stock
from Backend.i18n import tr


EXTENSION = ".json" # program files: the cycles and their parameters, the G-code is only written for the machine
VERSION = 3 # of the program file. 1: a pattern had one cycle ("inner") and its parameters among its own. 2: one stock, still
# written for a program with only one, so that older versions can read it

# what the job runs, in its order (Program.steps): a cycle (row) in the rotary position frame with its positions shifted
# by offset. text: instead of the cycle the lines a rotary pattern (row) writes before a copy, turns: they turn the axes
Step = namedtuple("Step", ["row", "frame", "offset", "text", "turns"], defaults=[(0, 0, 0), None, False])
# a step of the job as it is written, entry: the Toolpath of a cycle with moves, else the text
JobEntry = namedtuple("JobEntry", ["row", "frame", "entry"])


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

    ############################### operations: each stock begins one, the part is clamped again for it

    def operations(self):
        # the rows of every operation as a range, each begins with its stock
        starts = [row for row, cycle in enumerate(self.program_array) if cycle.starts_operation]
        return [range(start, end) for start, end in zip(starts, starts[1:] + [len(self.program_array)])]

    def operation_number(self, row):
        # index in operations() of the one a cycle belongs to
        return max(sum(cycle.starts_operation for cycle in self.program_array[:max(row, 0) + 1]) - 1, 0)

    def operation(self, row):
        # the rows of the operation a cycle belongs to, with its stock as the first one
        return self.operations()[self.operation_number(row)]

    def operation_cycles(self, row):
        # the rows of the operation that run, without the stock and the turned off cycles
        return [r for r in self.operation(row)[1:] if self.program_array[r].enabled]

    def operation_name(self, row):
        # name of the program for the files of an operation, with its number if there are several
        return self.name if len(self.operations()) == 1 else f"{self.name} - Operation {self.operation_number(row) + 1}"

    def job_name(self, row):
        # the file the operation of a cycle is uploaded as to the machine
        return self.operation_name(row) + ".gcode"

    def stock_at(self, row):
        # the CycleStock the cycle mills
        return self.program_array[self.operation(row).start]

    def label(self, index):
        # text of a cycle in the list, the cycles are numbered from 1 below the stock
        cycle = self.program_array[index]
        name = cycle.title or cycle.name
        if not cycle.starts_operation:
            return f"{index}: {name}"
        if len(self.operations()) == 1:
            return name
        return tr("Operation {number}: {name}").format(number=self.operation_number(index) + 1, name=name)

    def summary(self, index):
        # second line of a cycle in the list. A cycle with a name of the user also has what its own one tells, e.g. the
        # number of a tool change
        cycle = self.program_array[index]
        own = cycle.name if cycle.title and cycle.name != type(cycle).name else ""
        return "  ".join(text for text in (own, cycle.summary()) if text)

    def run_time(self, index):
        # run time of a cycle in s, of a pattern that of all cycles in it. None if it isn't known or has no moves
        if not self.program_array[index].enabled:
            return None
        times = [cycle.run_time for cycle in self.program_array[index:self.block_end(index)]
                 if cycle.enabled and cycle.run_time is not None]
        return sum(times) if times else None

    ############################### patterns: the cycles in them have a higher level and follow them

    def block_end(self, row):
        # the row after a cycle, for a pattern after the last cycle in it
        level = self.program_array[row].level
        end = row + 1
        while end < len(self.program_array) and self.program_array[end].level > level:
            end += 1
        return end

    def heads(self, rows):
        # the sorted rows without those in a pattern that is one of them too
        heads, end = [], 0
        for row in sorted(rows):
            if row >= end:
                heads.append(row)
                end = self.block_end(row)
        return heads

    def block_rows(self, rows):
        # the rows with all cycles of the patterns among them, sorted
        return [row for head in self.heads(rows) for row in range(head, self.block_end(head))]

    def parents(self, row):
        # the patterns a cycle is in, the innermost first
        parents = []
        level = self.program_array[row].level
        while level > 0 and row > 0:
            row -= 1
            if self.program_array[row].level < level:
                level = self.program_array[row].level
                parents.append(self.program_array[row])
        return parents

    def rotary_pattern(self, row):
        # the row of the rotary pattern a cycle is in (or is), None without one. It can't be in another pattern
        while self.program_array[row].level > 0:
            row -= 1
        return row if self.program_array[row].turns else None

    def copy_frames(self, row, frame):
        # the frames of the copies a rotary pattern makes of a cycle, the first one is the given frame of the cycle
        pattern = self.rotary_pattern(row)
        return [frame] if pattern is None else self.program_array[pattern].turned_frames(frame)

    def last_head(self):
        # the last cycle that isn't in a pattern
        return self.heads(range(len(self.program_array)))[-1]

    def extract(self, rows):
        # copies of the cycles, a pattern with those in it, with levels counted from their topmost one
        copies = []
        for head in self.heads(rows):
            for cycle in self.program_array[head:self.block_end(head)]:
                copies.append(copy.deepcopy(cycle))
                copies[-1].level -= self.program_array[head].level
        return copies

    def set_enabled(self, rows, enabled):
        # a pattern switches the cycles in it too, a cycle that is turned on also the patterns it is in
        for row in self.block_rows(rows):
            if self.program_array[row].starts_operation:
                continue
            self.program_array[row].enabled = enabled
            if enabled:
                for pattern in self.parents(row):
                    pattern.enabled = True

    def fix_structure(self):
        # after cycles were moved: only a pattern can have cycles in it, and those in a turned off one are off
        previous = None
        off = None # level of the turned off pattern the cycle is in
        for cycle in self.program_array:
            if cycle.starts_operation: # never in a pattern and always on
                cycle.level, cycle.enabled = 0, True
            cycle.level = min(cycle.level, 0 if previous is None else previous.level + previous.pattern)
            if off is not None and cycle.level <= off:
                off = None
            if off is not None:
                cycle.enabled = False
            elif cycle.pattern and not cycle.enabled:
                off = cycle.level
            previous = cycle

    def sync_stock(self, library, machine_model = None):
        # updates the block of every stock the views show, while the size comes from the cycles the parameters show it too
        for operation in self.operations():
            stock = self.program_array[operation.start]
            stock.block = block = self.stock_block(operation.start, self.cuts(library, operation))
            if stock.auto() and block is not None:
                stock.set_block(block)
            if stock.centered():
                stock.center_datum()
            stock.machine_zero = None
            if machine_model is not None:
                kinematics = MachineKinematics(machine_model, stock.datum())
                if kinematics.problem is None:
                    stock.machine_zero = [round(float(value), 3) + 0.0 for value in kinematics.machine_zero()]

    def frames(self):
        # per cycle the rotary position it runs in, all axes are at 0 when an operation starts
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

    def cuts(self, library, operation):
        # per cycle the material it removes, None if it removes nothing, has unreadable parameters (written by hand) or
        # isn't in the operation (a range of operations())
        cuts = []
        for index, (cycle, frame) in enumerate(zip(self.program_array, self.frames())):
            if not cycle.enabled or index not in operation:
                cuts.append(None)
                continue
            try:
                cut = cycle.cut(self.tool_radius(index, library), self.parents(index))
                if cut is not None:
                    cut = cut._replace(frame=frame, copies=tuple(self.copy_frames(index, frame)[1:]),
                                       undercut=self.undercuts(index, library))
            except (KeyError, ValueError, TypeError):
                cut = None
            cuts.append(cut)
        return cuts

    def undercuts(self, index, library):
        # Cut.undercut of the cycle with its copies
        cycle = self.program_array[index]
        if not cycle.params.get("UNDERCUT", (None, 0))[1]:
            return ()
        number = self.active_tool(index)
        tool = self.library_tool(index, library) or (library.geometry(number) if number is not None else None)
        try:
            return tuple(filter(None, (copy.undercut(tool) for copy in cycle.copies(self.parents(index)))))
        except PathError:
            return ()

    def stock_block(self, row, cuts):
        # the raw material of the operation of a cycle: the defined stock if it is valid, else the block around the cuts of
        # the operation (None without any)
        stock = self.stock_at(row).stock()
        return stock if stock is not None and stock.valid() else Stock.from_cuts(cuts, self.stock_at(row).shape())

    def active_tool(self, index):
        # tool number selected by the last tool change of the operation up to cycle "index", None without a tool change
        tool_number = None
        for cycle in self.program_array[:index + 1]:
            if cycle.enabled:
                tool_number = cycle.tool_after(tool_number)
        return tool_number

    def material(self, row):
        # name of the material a cycle cuts, "" if none is chosen
        return self.stock_at(row).material()

    def library_tool(self, index, library):
        # the Tool active at cycle "index" with its cutting data for the material of its stock. None without a tool
        # change, or if the library can't give it (library.problem() says why)
        tool_number = self.active_tool(index)
        return library.resolve(tool_number, self.material(index)) if tool_number is not None else None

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
            errors = cycle.all_errors(self.library_tool(index, library)) + self.angle_errors(index, library.machine_model)
        except (KeyError, ValueError, TypeError):
            return [CycleError(tr("A parameter is missing or isn't a number."))] # e.g. written by hand
        if cycle.pattern and self.block_end(index) == index + 1:
            errors.append(CycleError(tr("The pattern is empty: add a cycle while it is selected, or move the cycle below "
                                        "it into it (right-click, Into Pattern above).")))
        for problem in (self.rotation_problem(index), self.copy_problem(index)):
            if problem:
                errors.append(CycleError(problem))
        if isinstance(cycle, CycleToolChange):
            problem = library.problem(cycle.tool_number(), self.material(index))
            if problem:
                errors.append(CycleError(problem, "T" if library.get(cycle.tool_number()) is None else None))
        if cycle.starts_operation and cycle.material() and library.material(cycle.material()) is None:
            errors.append(CycleError(tr("The material \"{material}\" is not in the tool database, choose another one "
                                        "or add it on the Materials page (Prepare).").format(material=cycle.material()),
                                     "MATERIAL"))
        return errors

    def angle_errors(self, index, model):
        # the angles of a cycle that turns axes which these can't stop at on the machine (MachineModel, None without)
        cycle = self.program_array[index]
        if model is None:
            return []
        if isinstance(cycle, CycleRotateAxes): # only the angles it names, the others were turned to before
            problems = [(model.angle_problem(key, cycle.value(key)), key) for key in cycle.ANGLES if key in cycle.params]
            return [CycleError(text, key) for text, key in problems if text]
        if cycle.turns and not cycle.pattern_errors():
            axis = cycle.axis()
            for k, frame in enumerate(cycle.turned_frames(self.frames()[index])[1:], 2): # the first is where the axes are
                problem = model.angle_problem(axis, getattr(frame, axis.lower()))
                if problem:
                    return [CycleError(tr("Copy {number}: {problem}").format(number=k, problem=problem), "SEGMENT")]
        return []

    def rotation_problem(self, index):
        # the axes would only turn once, not for every copy: refused so that nobody expects it, "" if it is fine.
        # A rotary pattern turns them itself, but only for the whole program part in it
        cycle = self.program_array[index]
        if cycle.level > 0 and isinstance(cycle, (CycleRotateAxes, CycleResetRotation)):
            return tr("The rotary axes can't be turned in a pattern, move this cycle out of it.")
        if any(pattern.turns and pattern.level > 0 for pattern in [cycle, *self.parents(index)]):
            return tr("A Rotary Pattern can't be in another pattern, move it out of it.")
        return ""

    def copy_problem(self, row, frames = None):
        # a cycle the CAM can't move (free G-code) in a copy of a rotary pattern whose axes are all back at 0: the
        # machine uses the original zero there, only the calculated moves are shifted to the place of the copy
        cycle = self.program_array[row]
        if cycle.makes_toolpath() or cycle.pattern or cycle.reference or cycle.tool_params or self.rotary_pattern(row) is None:
            return ""
        frames = self.frames() if frames is None else frames
        if any(any(frame.offset()) for frame in self.copy_frames(row, frames[row])):
            return tr("A copy of the Rotary Pattern turns all axes back to 0, where the machine uses the original zero. "
                      "The CAM moves its cycles there, but not free G-code. Change the angles so that no copy has all of "
                      "them at 0, or move this cycle out of the pattern.")
        return ""

    def save(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(self.to_data(), indent=2, ensure_ascii=False) + "\n")

    def to_data(self):
        # the first stock on its own, those of further operations are entries among the cycles
        return {"version": VERSION if len(self.operations()) > 1 else 2, "stock": self.program_array[0].to_data()["params"],
                "cycles": self.cycles_data(self.program_array[1:])}

    @staticmethod
    def cycles_data(cycles):
        # the entries of a program file, a pattern has those of the cycles in it as "cycles"
        result = []
        patterns = [] # (level, entries) of the patterns the next cycle can be in
        for cycle in cycles:
            entry = cycle.to_data()
            while patterns and patterns[-1][0] >= cycle.level:
                patterns.pop()
            (patterns[-1][1] if patterns else result).append(entry)
            if cycle.pattern:
                entry["cycles"] = []
                patterns.append((cycle.level, entry["cycles"]))
        return result

    @staticmethod
    def cycles_from_data(data, level = 0):
        # the cycles in program order, those of a pattern after it
        cycles = []
        for entry in data:
            if "inner" in entry:
                entry = Program.split_pattern(entry)
            cycle = Cycle.from_data(entry)
            cycle.level = level
            cycles.append(cycle)
            cycles += Program.cycles_from_data(entry.get("cycles", []), level + cycle.pattern)
        return cycles

    @staticmethod
    def split_pattern(entry):
        # a pattern of version 1: its one cycle was "inner" (the code) and shared the parameters of the pattern
        own = next((cls._default_params for cls in Cycle.__subclasses__() if cls.code == entry.get("cycle")), {})
        params = entry.get("params", {})
        switch = {"enabled": entry["enabled"]} if "enabled" in entry else {}
        inner = {"cycle": entry["inner"], "params": {k: v for k, v in params.items() if k not in own}, **switch}
        return {"cycle": entry.get("cycle"), "params": {k: v for k, v in params.items() if k in own}, **switch,
                "cycles": [inner]}

    def gcode_text(self, library, row = 0, rows = None, continues = False):
        """
        The G-code job of the operation of a cycle (row) for the machine, or with rows (sorted indices, all of this
        operation) a job of only those cycles that runs like they do in the program: the tool and the rotary position active
        before the first of them are set first. Both load the saved zero of the stock. continues: rows are the rest of the program from a cycle on; in a rotary pattern only the first copy
        starts at that cycle. Turned off cycles are left out. Returns the text and a list of (row, byte offset of its
        first line in the UTF-8 text) in the order they run, with every copy of a rotary pattern (the machine reports
        the position in the file it runs)
        """
        lines = ["; " + self.job_name(row), *self.stock_at(row).zero_lines()]
        starts = []
        partial = rows is not None
        rows = [r for r in self.operation_cycles(row) if not partial or r in rows]
        if partial and rows:
            lines[0] += f": cycles {self.label(rows[0]).split(':')[0]} to {self.label(rows[-1]).split(':')[0]}"
            lines += self.setup_lines(rows[0], library)
        offset = sum(len(line.encode("utf-8")) + 1 for line in lines)
        for row, _, entry in self.job_entries(rows, library, continues):
            text = entry if isinstance(entry, str) else entry.text()
            starts.append((row, offset))
            lines.append(text)
            offset += len(text.encode("utf-8")) + 1
        lines += ["; End of Program", "Resting_Position"]
        return "\n".join(lines), starts

    @property
    def all_job_name(self):
        # the file all operations are uploaded as together
        return f"{self.name} - All Operations.gcode"

    def all_operations_text(self, library, chunks, top, stops):
        """
        One job of all operations, chunks: their cycles in the order to run (operationOrder.plan). top: highest Z of the
        machine, where it changes the tool and goes from part to part. stops: the job pauses for every tool change but the
        first, M6 itself only switches the tool data. Returns the text and the byte offsets like gcode_text
        """
        up = f"_Machine_Move Z={top:g} F=6000"
        starts, lines = [], ["; " + self.all_job_name]
        offset = len(lines[0].encode("utf-8")) + 1
        operations, frames = self.operations(), self.frames()
        tool = operation = None

        def add(text, row = None):
            nonlocal offset
            if row is not None:
                starts.append((row, offset))
            lines.append(text)
            offset += len(text.encode("utf-8")) + 1

        for chunk in chunks:
            stock = operations[chunk.operation].start
            first = chunk.rows[0]
            change, other = chunk.tool != tool, chunk.operation != operation
            if change or other:
                add(up)
            if change and stops and tool is not None:
                add(f"; Change to T{chunk.tool}, then resume\nPAUSE", chunk.change)
            if other:
                add("\n".join(["; " + self.label(stock), *self.stock_at(stock).zero_lines()]))
            if change:
                add(self.program_array[chunk.change].program_gcode(self.library_tool(chunk.change, library)), chunk.change)
            if other and frames[first - 1].turned():
                add(self.turn_line(frames[first - 1]))
            for row, _, entry in self.job_entries(chunk.rows, library):
                add(entry if isinstance(entry, str) else entry.text(), row)
            tool, operation = chunk.tool, chunk.operation
        add("; End of Program\nResting_Position")
        return "\n".join(lines), starts

    def steps(self, rows, library, continues = False):
        """
        The Steps of a job of the rows (sorted, only enabled cycles): one per cycle, but the cycles of a rotary pattern
        come once per copy, all of them before the axis turns on. Each copy starts with the tool the first one had, and
        after the last one the axis turns back, so the cycles after the pattern run in the position before it.
        """
        steps = []
        frames = self.frames()
        rows = list(rows)
        while rows:
            pattern = self.rotary_pattern(rows[0])
            if pattern is None:
                row = rows.pop(0)
                steps.append(Step(row, frames[row]))
                continue
            end = self.block_end(pattern)
            chosen = [row for row in rows if row < end]
            rows = rows[len(chosen):]
            cycles = [row for row in chosen if row != pattern]
            # those of the following copies
            again = [row for row in range(pattern + 1, end) if self.program_array[row].enabled] if continues else cycles
            copies = self.copy_frames(pattern, frames[pattern]) if again else [frames[pattern]]
            for number, frame in enumerate(copies):
                lines = []
                if number == 0 and pattern in chosen:
                    lines.append("; " + self.program_array[pattern].create_gcode())
                if len(copies) > 1:
                    lines.append(f"; Rotary copy {number + 1} of {len(copies)}")
                if number > 0:
                    lines.append(self.turn_line(frame))
                    lines += self.tool_lines(cycles, again, library)
                    cycles = again
                if lines:
                    steps.append(Step(pattern, frame.machine(), text="\n".join(lines), turns=number > 0))
                steps += [Step(row, frame.machine(), frame.offset()) for row in cycles]
            if len(copies) > 1:
                steps.append(Step(pattern, frames[pattern], text="; Turn back\n" + self.turn_line(frames[pattern]),
                                  turns=True))
        return steps

    @staticmethod
    def turn_line(frame):
        return CycleRotateAxes.frame_line(frame) if frame.turned() else CycleResetRotation.code

    def tool_lines(self, before, rows, library):
        # the tool change between two copies of a rotary pattern, if the first one (the rows before) ends with another
        # tool than the next one (rows) starts with
        wanted = self.active_tool(rows[0] - 1)
        active = self.active_tool(before[0] - 1) if before else wanted
        for row in before:
            active = self.program_array[row].tool_after(active)
        first = next((row for row in rows if not (self.program_array[row].pattern or self.program_array[row].reference)), None)
        if wanted is None or wanted == active or first is None or self.program_array[first].tool_params:
            return []
        return [CycleToolChange(f"M6 T{wanted}").program_gcode(library.resolve(wanted, self.material(rows[0])))]

    def job_entries(self, rows, library, continues = False):
        """
        The JobEntry of every step. Where two cycles with moves follow each other with the same tool and spindle speed,
        the spindle keeps running between them: the first leaves out the stop, the second the spin-up. Anything else in
        between (a tool change, a rotation, G-code) stops it as before.
        """
        entries = []
        previous = None # the last Toolpath
        running = None # (tool number, RPM) the last Toolpath ends with, None if the spindle stops
        for row, frame, offset, text, turns in self.steps(rows, library, continues):
            cycle = self.program_array[row]
            if text is not None or cycle.pattern or cycle.reference:
                # the cycles in a pattern have the moves, a drawing has none. The spindle only stops if the axes turn
                entries.append(JobEntry(row, frame, "; " + cycle.create_gcode() if text is None else text))
                if turns:
                    running = None
                continue
            tool = self.library_tool(row, library)
            problem = self.rotation_problem(row) or (self.copy_problem(row) if any(offset) else "")
            if problem:
                entries.append(JobEntry(row, frame, cycle.error_line(ToolpathError(problem))))
                running = None
                continue
            if not cycle.makes_toolpath() or tool is None:
                entries.append(JobEntry(row, frame, cycle.program_gcode(tool, self.parents(row))))
                running = None
                continue
            tool.limits = tool.limits.turned(frame) # the Tool was made for this step
            rpm = tool.speed_and_feed()[0]
            keeps = running == (tool.number, rpm)
            try:
                path = cycle.toolpath(tool, rpm if keeps else None, self.parents(row), offset)
            except ToolpathError as error:
                entries.append(JobEntry(row, frame, cycle.error_line(error)))
                running = None
                continue
            if keeps:
                previous.keep_spindle = True # only now that this cycle's moves exist
            entries.append(JobEntry(row, frame, path))
            previous = path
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
            lines.append(self.turn_line(frame))
        elif any(cycle.enabled and isinstance(cycle, (CycleRotateAxes, CycleResetRotation))
                 for cycle in self.program_array[self.operation(row).start:row]):
            lines.append(CycleResetRotation.code)
        return lines

    def part_warnings(self, library, row):
        # {row: text} of the cycles of an operation (that of cycle row) that mill into an imported part, calculated now (Cycle.part_warning comes from a thread)
        parts = partCheck.Parts(self).rows
        if not any(r in self.operation(row) for r in parts):
            return {}
        from Backend.simulation import Timeline
        return partCheck.warnings(self, Timeline(self, library, row))

    def save_warnings(self, library, row):
        # of the operation of a cycle (row), per cycle whose lines in the job can't run on the machine, or that mills into the part: "<label>: <reason>"
        warnings = []
        into_part = self.part_warnings(library, row)
        for index in self.operation(row):
            cycle = self.program_array[index]
            if not cycle.enabled:
                continue
            warning = cycle.save_warning(self.library_tool(index, library), self.parents(index))
            if warning:
                warnings.append(f"{self.label(index)}: {warning}")
            if index in into_part:
                warnings.append(f"{self.label(index)}: {into_part[index]}")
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
        self.program_array[0].set_values(data.get("stock", {}))
        self.program_array += self.cycles_from_data(data["cycles"])
        self.fix_structure()
