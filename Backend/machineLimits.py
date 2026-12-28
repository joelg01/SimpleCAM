import math

from Backend.rotaryFrame import rotation_y

LINEAR = ("X", "Y", "Z")
DEFAULT_SPINDLE = (3500.0, 25000.0) # RPM, like Tool and Set_Spindle_RPM in Macros/CNC_Mill
DEFAULT_VELOCITIES = {"X": 36000.0, "Y": 36000.0, "Z": 1500.0} # mm/min, like Macros/printer.cfg


class MachineLimits:
    """
    What the spindle and the axes of the machine can do (MachineModel.machine_limits): the range of the spindle speed,
    and the largest velocity of each axis. Every Tool of the library has them, for its RPM and for the feeds in the job.
    matrix: turns a direction in program coordinates to the axes of the machine, None if they are parallel
    """
    def __init__(self, spindle = DEFAULT_SPINDLE, velocities = None, matrix = None):
        self.spindle = tuple(spindle)
        self.velocities = tuple((velocities or DEFAULT_VELOCITIES)[axis] for axis in LINEAR)
        self.matrix = matrix

    def turned(self, frame):
        # for the cycles in a Frame: only the head (B) turns the program axes, A and C turn the part
        if frame.b == 0:
            return self
        return MachineLimits(self.spindle, dict(zip(LINEAR, self.velocities)), rotation_y(frame.b).tolist())

    def rpm(self, rpm):
        low, high = self.spindle
        return int(min(high, max(rpm, low)))

    def slowest(self, parts, feed):
        # feed, or less if an axis would be faster than it can. parts: the share of the feed each axis moves with
        for part, velocity in zip(parts, self.velocities):
            if part * feed > velocity:
                feed = velocity / part
        return feed if feed == round(feed, 1) else math.floor(feed * 10) / 10

    def line_feed(self, start, end, feed):
        # the feed of a line. A coordinate is None where it isn't known: the slowest direction it can have
        change = [None if a is None or b is None else b - a for a, b in zip(start, end)]
        if None in change:
            moving = [k for k in range(3) if end[k] is not None and change[k] != 0]
            return min((self.slowest(self.shares([float(k == axis) for k in range(3)]), feed) for axis in moving),
                       default=feed)
        length = math.hypot(*change)
        return self.slowest(self.shares([value / length for value in change]), feed) if length > 0 else feed

    def shares(self, direction):
        if self.matrix is None:
            return [abs(value) for value in direction]
        return [abs(sum(a * b for a, b in zip(row, direction))) for row in self.matrix]

    def arc_feed(self, length, height, feed):
        # an arc in the program XY plane of this length that climbs by height: it can run in every direction of the plane
        total = math.hypot(length, height)
        if total == 0:
            return feed
        flat, up = length / total, abs(height) / total
        rows = self.matrix or ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        return self.slowest([flat * math.hypot(row[0], row[1]) + up * abs(row[2]) for row in rows], feed)


DEFAULT_LIMITS = MachineLimits()
