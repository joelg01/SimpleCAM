"""
The moves of an operation of a program (the cycles of one stock) on a time axis, for the simulation on the program page. They come from Program.job_entries(), the
same Toolpaths the G-code job is written from, so the simulation shows the moves the machine gets.
The times come from the feeds at 100 %, the largest velocities and the accelerations of the axes (MachineLimits, planned by
Backend/motionPlan.py): without tool changes, turning the rotary axes and the moves to and from the program.
"""
import math
from bisect import bisect_right
from collections import namedtuple

import numpy as np

from Backend.motionPlan import Motion, durations
from Backend.rotaryFrame import IDENTITY
from Backend.toolpath import TRAVEL_FEED, Toolpath, arc_sweep

TRAVEL, CUT, PLUNGE = range(3) # kinds of a segment, the index of its color in the views
ARC_TOLERANCE = 0.01 # mm, how far the lines that show an arc may be away from it
ARC_MAX_STEP = math.radians(30)
# a rotary pattern with more copies than this, whose copies have different tool directions on the part, isn't cut along
# its moves: each direction would need a height map (Backend/materialRemoval.py). Each copy shows its finished shape
# when it starts instead
MAX_CUT_COPIES = 4

# a cycle with moves: its row, start and end in s, the radius and corner radius of its tool, the direction up the tool
# on the part and the rotation of its Frame (program to part), the length of the tool from the spindle nose, the length of
# its cutting edges and the radius of its shank above them, the angles (A, B, C), and how much the radius of a dovetail
# cutter shrinks per mm of height (taper)
Run = namedtuple("Run", ["row", "start", "end", "radius", "corner", "length", "cutter", "shank", "angles", "axis",
                         "rotation", "taper"])
# a cycle whose moves can't be calculated
Skipped = namedtuple("Skipped", ["row", "reason"])
# the simulation at one time. part: the tool tip on the part, axis: direction up the tool, segment: index of the running
# segment (all before it are done), feed in mm/min (0 while the tool waits), run: the Run of the cycle
State = namedtuple("State", ["row", "part", "axis", "radius", "segment", "feed", "run"])


def arc_points(start, end, center, ccw):
    # the points after the start of the lines that show an arc or a helix, and its length
    radius = math.hypot(start[0] - center[0], start[1] - center[1])
    sweep = arc_sweep(start, end, center, ccw)
    step = min(2 * math.acos(1 - ARC_TOLERANCE / radius), ARC_MAX_STEP) if radius > ARC_TOLERANCE else ARC_MAX_STEP
    count = max(math.ceil(abs(sweep) / step), 1)
    angle = math.atan2(start[1] - center[1], start[0] - center[0])
    points = [(center[0] + radius * math.cos(angle + sweep * k / count),
               center[1] + radius * math.sin(angle + sweep * k / count),
               start[2] + (end[2] - start[2]) * k / count) for k in range(1, count)]
    return points + [tuple(end)], math.hypot(radius * sweep, end[2] - start[2])


def arc_direction(point, center, ccw, flat, up):
    # unit vector along an arc at a point of it, flat and up: its parts in the XY plane and in Z
    x, y = point[0] - center[0], point[1] - center[1]
    factor = (flat if ccw else -flat) / (math.hypot(x, y) or 1)
    return [-y * factor, x * factor, up]


class Timeline:
    """
    row: a cycle of the operation (Program.operation), by default the first one.
    starts, ends: (n, 3) ends of the segments on the part, kinds: (n,) TRAVEL, CUT or PLUNGE, times: (n + 1,) in s,
    segment i runs from times[i] to times[i + 1], at an even speed (where it accelerates isn't shown). A segment without length is a wait (the spindle runs up).
    runs: one Run per cycle with moves, skipped: the cycles that can't be simulated.
    shapes: index in runs: (Cut, Frame) for the runs that show their finished shape instead of cutting along their moves
    (MAX_CUT_COPIES), the Cut of the cycle in the frame of that copy, None if it removes nothing
    """
    def __init__(self, program, library, row = 0):
        self.runs = []
        self.skipped = []
        self._starts, self._ends, self._kinds, self._feeds = [], [], [], []
        # the moves for the planner: (index of the first segment, number of segments, Motion), without a Motion a stop
        # that takes the seconds there: (first, count, None, seconds)
        self._moves = []
        cycles = program.program_array
        rows = program.operation_cycles(row)
        # the tool position in program coordinates, None where it isn't known: at the start of the operation, after the
        # axes turned (they retract first) and after free G-code. The move to the first known position isn't shown
        unknown = [None, None, None]
        position = unknown
        frame = IDENTITY
        starts, ends = [], []
        for row, step_frame, entry in program.job_entries(rows, library):
            if step_frame is not frame:
                frame = step_frame
                position = unknown
            if isinstance(entry, Toolpath):
                first = len(self._kinds)
                position = self.add_path(entry, position)
                if len(self._kinds) > first:
                    for points, parts in ((self._starts, starts), (self._ends, ends)):
                        parts.append(np.array(points[first:], dtype=float) @ frame.rotation.T + frame.point)
                    tool = program.library_tool(row, library)
                    radius = program.tool_radius(row, library)
                    shank = tool.shank_diameter / 2 if tool.shank_diameter else radius
                    self.runs.append(Run(row, first, len(self._kinds), radius, min(tool.corner_radius, radius), tool.values["length"],
                                         tool.values["cutter_length"], shank, (frame.a, frame.b, frame.c),
                                         frame.tool_axis(), frame.rotation, tool.taper()))
            elif cycles[row].pattern or cycles[row].reference:
                continue # the cycles in a pattern have the moves, a drawing has none
            elif cycles[row].makes_toolpath():
                skipped = Skipped(row, entry.split('MSG="', 1)[-1].rstrip('"'))
                if skipped not in self.skipped: # once, not for every copy of a rotary pattern
                    self.skipped.append(skipped)
                position = unknown
            elif not cycles[row].tool_params:
                position = unknown # free G-code can move the tool anywhere, a tool change doesn't move it
        self.starts = np.vstack(starts) if starts else np.zeros((0, 3))
        self.ends = np.vstack(ends) if ends else np.zeros((0, 3))
        self.kinds = np.array(self._kinds, dtype=int)
        self.times = np.concatenate(([0.0], np.cumsum(self.segment_durations())))
        # until here the runs had the indices of their segments
        self.runs = [run._replace(start=float(self.times[run.start]), end=float(self.times[run.end])) for run in self.runs]
        self.duration = float(self.times[-1])
        self.run_starts = [run.start for run in self.runs]
        self.shapes = self.finished_shapes(program, library, program.operation(row))

    def finished_shapes(self, program, library, operation):
        # the runs of the rotary patterns with more than MAX_CUT_COPIES copies in several tool directions
        groups = {}
        for index, run in enumerate(self.runs):
            pattern = program.rotary_pattern(run.row)
            if pattern is not None and program.program_array[pattern].count() > MAX_CUT_COPIES:
                groups.setdefault(pattern, []).append(index)
        shapes = {}
        cuts = None
        for indices in groups.values():
            axes = []
            for index in indices:
                if not any(axis @ self.runs[index].axis > 1 - 1e-9 for axis in axes):
                    axes.append(self.runs[index].axis)
            if len(axes) < 2:
                continue # all in one direction, they share one height map
            if cuts is None:
                cuts = program.cuts(library, operation)
            for index in indices:
                run = self.runs[index]
                cut = cuts[run.row]
                # the copy whose frame turns like the run (a copy at all angles 0 runs in the original frame, shifted)
                frame = None if cut is None else next(
                    (frame for frame in cut.frames() if np.allclose(frame.rotation, run.rotation, atol=1e-9)), None)
                shapes[index] = None if frame is None else (cut, frame)
        return shapes

    def segment_durations(self):
        # the planned time of each move, spread over its segments
        result = np.zeros(len(self._kinds))
        planned = durations([motion for _, _, motion, _ in self._moves])
        for (first, count, motion, seconds), duration in zip(self._moves, planned):
            if count:
                result[first:first + count] = (duration if motion is not None else seconds) / count
        return result

    def add_stop(self, count = 0, seconds = 0.0):
        # count: the segments (1 for a wait) that take the seconds
        self._moves.append((len(self._kinds) - count, count, None, seconds))

    def add_path(self, path, position):
        # the segments of one Toolpath in program coordinates, returns the position after it
        for name, *data in path.events:
            if name == "dwell":
                if None not in position:
                    self.add(position, position, TRAVEL, 0)
                    self.add_stop(1, data[0] / 1000)
                continue
            if name == "retract":
                z, feed = data
                target = [position[0], position[1], z if position[2] is None else max(position[2], z)]
                center = None
            elif name == "move":
                move = data[0]
                # an axis the cycle doesn't know yet stays where the cycle before left it
                target = [new if new is not None else old for new, old in zip(move.end, position)]
                feed, center = move.feed, move.center
            else:
                continue
            start, position = position, target
            if None in start or None in target or feed <= 0:
                self.add_stop() # what isn't shown, e.g. the axes turn
                continue
            travel = feed >= TRAVEL_FEED
            if center is None:
                points, length = [tuple(target)], math.dist(start, target)
                if length <= 0:
                    continue
                feed = path.limits.line_feed(start, target, feed)
                first_way = last_way = [(b - a) / length for a, b in zip(start, target)]
                speed, shares = feed / 60, path.limits.shares(first_way)
            else:
                points, length = arc_points(start, target, center, move.ccw)
                if length <= 0:
                    continue
                height = target[2] - start[2]
                flat = math.sqrt(max(length ** 2 - height ** 2, 0))
                feed = path.limits.arc_feed(flat, height, feed)
                shares = path.limits.arc_shares(flat, height)
                first_way, last_way = (arc_direction(point, center, move.ccw, flat / length, height / length)
                                       for point in (start, target))
                # the acceleration also has to keep it on the circle
                speed = min(feed / 60, math.sqrt(path.limits.acceleration(shares) * math.dist(start[:2], center)))
            kind = TRAVEL if travel else PLUNGE if target[2] < start[2] - 1e-9 else CUT
            self._moves.append((len(self._kinds), len(points),
                                Motion(length, speed, path.limits.acceleration(shares), first_way, last_way), 0.0))
            for point in points:
                self.add(start, point, kind, feed)
                start = point
        return position

    def add(self, start, end, kind, feed):
        self._starts.append(tuple(start))
        self._ends.append(tuple(end))
        self._kinds.append(kind)
        self._feeds.append(feed)

    def same_moves(self, other):
        # whether another Timeline shows the same: nothing that moves the tool has changed
        return (self.runs_key() == other.runs_key() and self.skipped == other.skipped
                and np.array_equal(self.starts, other.starts) and np.array_equal(self.ends, other.ends)
                and np.array_equal(self.kinds, other.kinds) and np.array_equal(self.times, other.times))

    def runs_key(self):
        # the arrays as plain numbers, tuples with arrays in them can't be compared
        return [run._replace(axis=tuple(run.axis), rotation=tuple(run.rotation.ravel().tolist())) for run in self.runs]

    def run_index(self, time):
        # index in runs of the cycle that runs at a time, at the border of two the later one
        return max(bisect_right(self.run_starts, time + 1e-6) - 1, 0)

    def state(self, time):
        # the State at a time in s, None without any moves
        if not self.runs:
            return None
        time = min(max(time, 0.0), self.duration)
        segment = min(int(np.searchsorted(self.times, time, side="right")) - 1, len(self.kinds) - 1)
        length = self.times[segment + 1] - self.times[segment]
        part = min((time - self.times[segment]) / length, 1.0) if length > 0 else 1.0
        point = self.starts[segment] + (self.ends[segment] - self.starts[segment]) * part
        run = self.runs[self.run_index(time)]
        feed = self._feeds[segment]
        if time >= self.duration:
            segment, feed = len(self.kinds), 0 # everything is done
        return State(run.row, point, run.axis, run.radius, segment, feed, run)
