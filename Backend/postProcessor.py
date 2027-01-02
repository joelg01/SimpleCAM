"""
Writes a program as G-code for other controllers (Export on the program page). The moves are those of
Program.job_entries(), the same as in the Klipper job, but unsplit (Toolpath.events) and in the dialect of the
controller, without any macro of Macros/. A new format is a subclass of PostProcessor in FORMATS.

What the Klipper job leaves to macros is written out here:
- Retract_Z ("up to Z or stay higher") needs the height the tool has. It is tracked across the cycles; where it isn't
  known (start, after a tool change or free G-code) the tool goes to the clearance height of the export options.
- Check_Tool has no counterpart, the tools are listed at the top of the file.
- The rotary axes need the transform of Macros/rotary_frame.py: a program that turns them is refused (problems()).
"""
import math
import os
import re

from Backend.Cycles.cycleCustomGcode import CycleCustomGcode
from Backend.i18n import N_, tr
from Backend.toolpath import TRAVEL_FEED, Toolpath, arc_sweep

COMMENT_LENGTH = 60 # characters, GRBL and its senders have short line buffers
SHORT_ARC = 0.01 # mm, a shorter arc is written as a line: its rounded ends could be the same, which is a full circle
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})


class ExportOptions:
    def __init__(self, clearance = 25.0, max_rpm = 25000, separate = False):
        self.clearance = clearance # Z the tool goes to where its height isn't known, above clamps and stock
        self.max_rpm = max_rpm # of the spindle, a faster cycle runs at it with the feeds reduced alike
        self.separate = separate # one file per tool


class PostProcessor:
    """One export: write() gives the files. The class attributes are the dialect."""
    key = "" # in the settings
    name = ""
    description = ""
    extension = ".nc"
    newline = "\n"
    has_options = True # clearance, spindle speed and files per tool
    default_separate = False
    separate_only = False # the controller has no tool change
    manual_tools = False # a file for one tool doesn't call the tool, the controller itself can't change it
    length_offset = False # G43 H<n> after the tool change, the tool table of the controller has the lengths
    header = ()
    footer = ("M30",)
    decimals = 4
    dwell_seconds = True # unit of G4 P, else ms
    straight_rapids = True # G0 moves on a straight line. Else G0 is only used along one axis or at the clearance height
    rapid_feed = False # G0 needs an F and changes the feed of G1
    travel_feed = TRAVEL_FEED # mm/min of the travel moves that aren't G0

    def __init__(self, program, library, options, row = 0):
        # row: a cycle of the operation to write (Program.operation)
        self.program = program
        self.row = row
        self.library = library
        self.options = options
        self.files = []
        self.lines = []
        self.forget_position()
        self.tool = None # number of the tool in the spindle
        self.offset_pending = False # G43 is written with the next move in Z
        self.rpm = 0 # the spindle runs at
        self.feed_factor = 1.0 # the spindle is slower than the cutting data by this

    ############################### what can't be exported

    @classmethod
    def problems(cls, program, library, row = 0):
        # why the operation of a cycle can't be exported, empty if it can
        cycles = program.program_array
        rows = [r for r in program.operation(row) if cycles[r].enabled]
        problems = [f"{program.label(row)}: " + " ".join(error.text for error in errors)
                    for row in rows if (errors := program.errors(row, library))]
        if not any(cycles[row].makes_toolpath() for row in rows):
            problems.append(tr("The program has no cycle that mills."))
        if cls.has_options and not problems:
            frames = program.frames()
            turned = [row for row in rows if any(frame.turned() for frame in program.copy_frames(row, frames[row]))]
            if turned:
                problems.append(tr("{cycle}: the rotary axes only work with the Klipper macros of SimpleCAM, this format "
                                   "can't turn them.").format(cycle=program.label(turned[0])))
        return problems

    @classmethod
    def warnings(cls, program, library, row = 0):
        # what to check before the files run on a machine
        warnings = program.save_warnings(library, row)
        datum = program.stock_at(row).saved_datum()
        if cls.has_options and datum is not None:
            warnings.append(tr("Datum {number} of the Stock is a zero saved on the Klipper machine, this format doesn't load it: "
                               "set the zero yourself before the start.").format(number=datum))
        if cls.has_options:
            warnings += [tr("{cycle}: free G-code is written unchanged, check that the controller knows it.").format(
                            cycle=program.label(r)) for r in program.operation_cycles(row)
                         if isinstance(program.program_array[r], CycleCustomGcode)]
        return warnings

    ############################### the files

    def write(self):
        # the files as a list of (tool number, text), one file with None as its number unless they are separate
        program = self.program
        separate = self.options.separate or self.separate_only
        rows = program.operation_cycles(self.row)
        entries = program.job_entries(rows, self.library)
        tools = {row: program.active_tool(row) for row in rows}
        used = list(dict.fromkeys(tools[row] for row, _, entry in entries if isinstance(entry, Toolpath)))
        if not separate:
            self.begin_file(used)
        for row, _, entry in entries:
            cycle = program.program_array[row]
            if cycle.pattern or not (isinstance(entry, Toolpath) or isinstance(cycle, CycleCustomGcode)):
                continue # a tool change is written before the first cycle that needs the tool
            if not self.lines or (separate and self.tool is not None and tools[row] != self.tool):
                if self.lines:
                    self.end_file(self.tool)
                self.begin_file([] if tools[row] is None else [tools[row]])
            if tools[row] is not None and tools[row] != self.tool:
                self.change_tool(tools[row], call=not (separate and self.manual_tools))
            if isinstance(entry, Toolpath):
                self.comment(f"{row}: {cycle.code}")
                self.write_path(entry)
            else:
                self.lines.append(entry)
                # it can have changed anything
                self.forget_position()
                self.lines.append("G90")
        self.end_file(self.tool if separate else None)
        return self.files

    def begin_file(self, tools):
        self.lines = []
        self.forget_position()
        self.tool = None
        self.rpm = 0
        self.write_start()
        self.comment(self.program.operation_name(self.row))
        for number in tools:
            tool = self.library.geometry(number)
            self.comment(f"T{number} D={self.number(tool.values['diameter'])} {tool.name}")
        self.lines += self.header

    def write_start(self):
        pass # lines that have to be the first ones

    def end_file(self, tool):
        self.stop_spindle()
        self.go_to_end()
        self.lines += self.footer
        self.files.append((tool, "\n".join(self.lines) + "\n"))

    def go_to_end(self):
        self.go_to_clearance()

    def change_tool(self, number, call):
        self.stop_spindle()
        if call:
            self.go_to_tool_change()
            self.lines.append(f"T{number} M6")
            self.offset_pending = self.length_offset
        self.tool = number
        self.forget_position()

    def go_to_tool_change(self):
        if self.position[2] is not None: # at the start of the file the tool stays where it is
            self.go_to_clearance()

    ############################### the moves

    def write_path(self, path):
        for name, *data in path.events:
            if name == "spindle":
                self.set_spindle(data[0])
            elif name == "dwell":
                seconds = data[0] / 1000
                self.lines.append(f"G4 P{self.number(seconds)}" if self.dwell_seconds else f"G4 P{round(data[0])}")
            elif name == "retract":
                self.retract(data[0])
            elif name == "move":
                self.write_move(data[0])
        if path.stop_pending and not path.keep_spindle:
            self.stop_spindle()

    def set_spindle(self, rpm):
        if rpm <= 0:
            self.stop_spindle()
            return
        self.rpm = min(rpm, round(self.options.max_rpm))
        self.feed_factor = self.rpm / rpm # the same feed per tooth
        self.lines.append(f"M3 S{self.rpm}")

    def stop_spindle(self):
        if self.rpm:
            self.lines.append("M5")
        self.rpm = 0

    def retract(self, z):
        if self.position[2] is None:
            self.go_to_clearance(z)
        elif z > self.position[2]:
            self.write_line((None, None, z), TRAVEL_FEED)

    def go_to_clearance(self, z = -math.inf):
        z = max(self.options.clearance, z)
        if self.position[2] is None or z > self.position[2]:
            self.write_line((None, None, z), TRAVEL_FEED)

    def write_move(self, move):
        if move.center is None:
            self.write_line(move.end, move.feed)
            return
        # at most half circles: no controller can take a full circle for no move or the other way round
        start, end, center = move.start, move.end, move.center
        sweep = arc_sweep(start, end, center, move.ccw)
        radius = math.dist(start[:2], center)
        if radius * abs(sweep) < SHORT_ARC:
            self.write_line(end, move.feed)
            return
        z0, z1 = self.position[2] if start[2] is None else start[2], end[2]
        count = max(math.ceil(abs(sweep) / math.pi - 1e-6), 1)
        angle0 = math.atan2(start[1] - center[1], start[0] - center[0])
        for k in range(1, count + 1):
            angle = angle0 + sweep * k / count
            point = end[:2] if k == count else (center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle))
            z = None if z1 is None else z0 + (z1 - z0) * k / count
            words = [f"X{self.number(point[0])}", f"Y{self.number(point[1])}"]
            if self.changed(2, z):
                words.append(f"Z{self.number(z)}")
            # from the rounded start, so both ends have the same radius
            words += [f"I{self.number(center[0] - self.position[0])}", f"J{self.number(center[1] - self.position[1])}"]
            self.add_words("G3" if move.ccw else "G2", words, self.path_feed(move.feed))
            self.set_position((*point, z))

    def write_line(self, target, feed):
        # only the axes that move
        axes = [axis for axis in range(3) if self.changed(axis, target[axis])]
        if not axes:
            return
        words = [f"{'XYZ'[axis]}{self.number(target[axis])}" for axis in axes]
        height = self.position[2]
        rapid = feed >= TRAVEL_FEED and (self.straight_rapids or len(axes) == 1
                                         or (2 not in axes and height is not None and height >= self.options.clearance))
        if 2 in axes and self.offset_pending:
            words = ["G43", f"H{self.tool}"] + words
            self.offset_pending = False
        if rapid and not self.rapid_feed:
            self.lines.append(" ".join(["G0"] + words))
        else:
            self.add_words("G0" if rapid else "G1", words, self.path_feed(feed))
        self.set_position(target)

    def path_feed(self, feed):
        return self.travel_feed if feed >= TRAVEL_FEED else round(feed * self.feed_factor, 1)

    def add_words(self, command, words, feed):
        if feed != self.feed:
            words = words + [f"F{self.number(feed)}"]
            self.feed = feed
        self.lines.append(" ".join([command] + words))

    ############################### helpers

    def forget_position(self):
        self.position = [None, None, None] # as written (rounded)
        self.feed = None

    def set_position(self, target):
        self.position = [old if new is None else round(new, self.decimals) for old, new in zip(self.position, target)]

    def changed(self, axis, value):
        return value is not None and (self.position[axis] is None
                                      or round(value, self.decimals) != round(self.position[axis], self.decimals))

    def number(self, value):
        text = f"{value:.{self.decimals}f}".rstrip("0").rstrip(".")
        return "0" if text in ("-0", "") else text

    @staticmethod
    def plain(text):
        # only characters every controller can read in a comment
        text = text.translate(UMLAUTS).encode("ascii", "ignore").decode()
        return re.sub(r"[^A-Za-z0-9 .,:=+/_-]+", " ", text)[:COMMENT_LENGTH].strip()

    def comment(self, text):
        self.lines.append(f"({self.plain(text)})")


class KlipperJob(PostProcessor):
    """The job as the machine page sends it."""
    key = "klipper"
    name = N_("Klipper (SimpleCAM macros)")
    description = tr("The same job the Machine page sends, as a file. **It needs the macros of SimpleCAM** on the machine "
                     "(folder Macros), and is the only format with rotary axes.")
    extension = ".gcode"
    has_options = False

    def write(self):
        return [(None, self.program.gcode_text(self.library, self.row)[0] + "\n")]


class Grbl(PostProcessor):
    key = "grbl"
    name = "GRBL"
    description = tr("GRBL 1.1 and controllers based on it (hobby routers with an Arduino, FluidNC, grblHAL). **GRBL has no "
                     "tool change**: with one file per tool you change the tool and set Z zero between the files. In one "
                     "file the program has M6, which your sender has to handle.")
    default_separate = True
    manual_tools = True
    header = ("G21 G90 G17 G94", "G91.1")


class LinuxCnc(PostProcessor):
    key = "linuxcnc"
    name = "LinuxCNC"
    description = tr("LinuxCNC. **Tool lengths come from its tool table** (G43 after each tool change), with the same T "
                     "numbers as in the program.")
    extension = ".ngc"
    length_offset = True
    header = ("G21 G90 G17 G94", "G40 G49 G80", "G91.1", "G64 P0.01")


class Mach3(PostProcessor):
    key = "mach3"
    name = "Mach3"
    description = tr("Mach3. **Tool lengths come from its tool table** (G43 after each tool change), with the same T numbers "
                     "as in the program. Waiting times are in seconds: \"G04 Dwell in ms\" in the general config of Mach3 "
                     "must be off.")
    extension = ".tap"
    length_offset = True
    header = ("G21 G90 G17 G94", "G40 G49 G80", "G91.1")


class Fanuc(PostProcessor):
    key = "fanuc"
    name = "Fanuc / Haas"
    description = tr("Fanuc, Haas and similar industrial controls. **Tool lengths come from the offset table** (G43 with H = "
                     "tool number). The machine goes to its Z home (G28) before each tool change and at the end. The program "
                     "number is O0001.")
    newline = "\r\n"
    length_offset = True
    header = ("G21 G90 G17 G94", "G40 G49 G80")
    footer = ("M30", "%")
    decimals = 3
    dwell_seconds = False
    straight_rapids = False
    travel_feed = 5000

    def number(self, value):
        # without a decimal point many of these controls read 0.001 mm
        text = super().number(value)
        return text if "." in text else text + "."

    def comment(self, text):
        super().comment(self.plain(text).upper())

    def write_start(self):
        self.lines += ["%", f"O{len(self.files) + 1:04d}"]

    def go_to_tool_change(self):
        self.lines += ["G91 G28 Z0.", "G90"]
        self.position[2] = None

    def go_to_end(self):
        self.go_to_tool_change()


class Marlin(PostProcessor):
    key = "marlin"
    name = "Marlin"
    description = tr("Marlin on a printer or router with a spindle. The firmware needs arcs (ARC_SUPPORT) and the spindle "
                     "commands M3/M5 **with the speed in RPM**. There is one file per tool, change the tool and set Z zero "
                     "between them.")
    extension = ".gcode"
    separate_only = True
    manual_tools = True
    header = ("G21", "G90")
    footer = ("M400",) # not M30, it deletes a file from the SD card
    dwell_seconds = False
    rapid_feed = True

    def comment(self, text):
        self.lines.append(f"; {self.plain(text)}")


FORMATS = (KlipperJob, Grbl, LinuxCnc, Mach3, Fanuc, Marlin) # in the order of the dropdown


def file_paths(path, files):
    # where the files of write() go: the chosen path, with a number and the tool in the name if there are several
    if len(files) == 1:
        return [path]
    base, extension = os.path.splitext(path)
    return [f"{base}_{number}" + ("" if tool is None else f"_T{tool}") + extension
            for number, (tool, _) in enumerate(files, 1)]


def write_files(paths, files, newline):
    for path, (_, text) in zip(paths, files):
        with open(path, "w", encoding="utf-8", newline=newline) as f:
            f.write(text)
