import math

from Backend.machineLimits import DEFAULT_LIMITS
from Backend.profilePath import number


# The moves of a cycle as plain G-code for the machine. The cycles describe their moves like the Klipper macros did
# (absolute positions, an axis that isn't given stays, a move without a feed keeps the last one), the writer splits them
# into pieces that take at most SEGMENT_TIME at 100 % feed, so a change of the feed override is used quickly: Klipper
# applies M220 only to the moves it hasn't planned yet.

SEGMENT_TIME = 0.2 # s at 100 % feed
TRAVEL_FEED = 15000 # mm/min, moves above the material
SAVE_DISTANCE_Z = 5 # the approach height is this far above the material, at least Z = this
DWELL_SPINDLE = 1000 # ms, the spindle runs up before the tool moves


class Move:
    """A move for the views and checks: a line (center None) or an arc from start to end, positions (x, y, z)."""
    def __init__(self, start, end, feed, center = None, ccw = True):
        self.start = start
        self.end = end
        self.feed = feed
        self.center = center
        self.ccw = ccw


class Toolpath:
    """
    Collects the G-code of one cycle. The position is None until the first retract: the machine starts where the
    previous cycle or the operator left it.
    The spindle keeps running between two starts with the same RPM: stop_spindle() only marks the stop, the next
    command writes it, a start() with the same RPM drops it together with the spin-up (pattern copies, the circle
    pocket inside a polygon pocket). spindle_rpm: the spindle already runs at this RPM when the path begins (the
    previous cycle of the job kept it running), keep_spindle: the next cycle of the job runs at the same RPM, text()
    leaves out the stop at the end.
    limits: the MachineLimits, a move is written with a lower feed where an axis can't move as fast. The events keep the
    feed the cycle gave, TRAVEL_FEED marks the travel moves in them.
    """
    def __init__(self, spindle_rpm = None, keep_spindle = False, limits = DEFAULT_LIMITS):
        self.limits = limits
        self.lines = []
        self.moves = []
        self.events = [] # everything in order as the cycle gave it: ("move", Move), ("spindle", rpm), ("dwell", ms),
                         # ("retract", z, feed), ("check", radius)
        self.position = [None, None, None]
        self.feed = None # the modal feed of the machine (mm/min)
        self.written_feed = None # the last F in the text
        self.rpm = spindle_rpm # what the spindle runs at, None if unknown
        self.stop_pending = False # stop_spindle() was called, nothing has been written since
        self.keep_spindle = keep_spindle

    ############################### the commands

    def comment(self, text):
        self.lines.append(f"; {text}")

    def raw(self, line):
        self.flush_stop()
        self.lines.append(line)

    def start(self, tool, rpm, z_save):
        # stops the program if the active tool on the machine isn't the one the moves are calculated for, turns on the
        # spindle (unless it runs at rpm) and goes up to the approach height (or stays higher)
        running = self.rpm == rpm and rpm is not None
        self.stop_pending = self.stop_pending and not running
        self.lines.append(f"Check_Tool RADIUS={number(tool.values['diameter'] / 2)}")
        self.events.append(("check", tool.values["diameter"] / 2))
        self.lines.append("G90")
        if not running:
            self.spindle(rpm)
            self.dwell(DWELL_SPINDLE)
        self.retract(z_save, TRAVEL_FEED)

    def spindle(self, rpm):
        self.stop_pending = False # a new speed replaces a stop that wasn't written yet
        self.lines.append(f"Set_Spindle_RPM RPM={rpm}")
        self.events.append(("spindle", rpm))
        self.rpm = rpm

    def stop_spindle(self):
        # the end of a cycle: written with the next command, or by text() unless the next cycle keeps the spindle
        self.stop_pending = True

    def flush_stop(self):
        if self.stop_pending:
            self.spindle(0)

    def dwell(self, milliseconds):
        self.flush_stop()
        self.lines.append(f"G4 P{milliseconds:g}")
        self.events.append(("dwell", milliseconds))

    def retract(self, z, feed):
        # up to z, or stays where it is if it is higher: the only move that depends on where the machine is
        self.flush_stop()
        written = self.limits.line_feed((0, 0, 0), (0, 0, 1), feed)
        self.lines.append(f"Retract_Z Z={number(z)} F={number(written)}")
        self.events.append(("retract", z, feed))
        self.feed, self.written_feed = feed, written
        self.position[2] = None if self.position[2] is None else max(self.position[2], z)

    def line(self, x = None, y = None, z = None, f = None):
        # a straight move to absolute coordinates, an axis that isn't given keeps its value
        feed = self.take_feed(f)
        start = list(self.position)
        end = [value if value is not None else current for value, current in zip((x, y, z), start)]
        given = [value is not None for value in (x, y, z)]
        known = all(value is not None for value in start)
        length = math.dist(start, end) if known else 0.0
        written = self.limits.line_feed(start, end, feed)
        count = self.pieces(length, written) if known else 1
        for k in range(1, count + 1):
            point = [s + (e - s) * k / count if known else e for s, e in zip(start, end)]
            self.write_move("G1", point, given, written)
        self.add_move(start, end, feed)

    def arc(self, ccw, x, y, i, j, z = None, f = None):
        # an arc in the XY plane around the start plus (i, j), a helix if z is given
        feed = self.take_feed(f)
        start = list(self.position)
        if start[0] is None or start[1] is None:
            raise ValueError("An arc needs a known start")
        center = (start[0] + i, start[1] + j)
        end = [x, y, z if z is not None else start[2]]
        sweep = arc_sweep(start, end, center, ccw)
        radius = math.hypot(i, j)
        dz = (end[2] - start[2]) if start[2] is not None and end[2] is not None else 0.0
        written = self.limits.arc_feed(radius * abs(sweep), dz, feed)
        count = self.pieces(math.hypot(radius * abs(sweep), dz), written)
        angle0 = math.atan2(start[1] - center[1], start[0] - center[0])
        piece_start = start
        for k in range(1, count + 1):
            if k == count:
                point = end
            else:
                angle = angle0 + sweep * k / count
                point = [center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle),
                         start[2] + dz * k / count if z is not None and start[2] is not None else end[2]]
            words = [f"X{number(point[0])}", f"Y{number(point[1])}"]
            if z is not None:
                words.append(f"Z{number(point[2])}")
            words += [f"I{number(center[0] - piece_start[0])}", f"J{number(center[1] - piece_start[1])}"]
            self.write(("G3" if ccw else "G2") + " " + " ".join(words), written)
            piece_start = point
        self.position = list(end)
        self.moves.append(Move(tuple(start), tuple(end), feed, center, ccw))
        self.events.append(("move", self.moves[-1]))

    ############################### helpers

    def take_feed(self, f):
        if f is not None:
            self.feed = f
        if self.feed is None:
            raise ValueError("A move needs a feed")
        return self.feed

    @staticmethod
    def pieces(length, feed):
        return max(math.ceil(length / (feed / 60 * SEGMENT_TIME) - 1e-9), 1) if feed > 0 else 1

    def write_move(self, command, point, given, feed):
        words = [f"{axis}{number(value)}" for axis, value, is_given in zip("XYZ", point, given) if is_given]
        self.write(command + " " + " ".join(words), feed)

    def write(self, text, feed):
        self.flush_stop()
        if feed != self.written_feed:
            text += f" F{number(feed)}"
            self.written_feed = feed
        self.lines.append(text)

    def add_move(self, start, end, feed):
        self.position = list(end)
        self.moves.append(Move(tuple(start), tuple(end), feed))
        self.events.append(("move", self.moves[-1]))

    def text(self):
        stop = ["Set_Spindle_RPM RPM=0"] if self.stop_pending and not self.keep_spindle else []
        return "\n".join(self.lines + stop)


def arc_sweep(start, end, center, ccw):
    # signed angle of the arc in radians, like Klipper's G2/G3: counterclockwise positive, an end on the start is a
    # full circle
    a0 = math.atan2(start[1] - center[1], start[0] - center[0])
    a1 = math.atan2(end[1] - center[1], end[0] - center[0])
    sweep = a1 - a0
    if ccw:
        while sweep <= 1e-12:
            sweep += 2 * math.pi
    else:
        while sweep >= -1e-12:
            sweep -= 2 * math.pi
    return sweep
