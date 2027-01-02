import copy
import math

import numpy as np
from manifold3d import CrossSection, FillRule

from Backend.cutShapes import arc
from Backend.i18n import tr


# A path of lines and arcs written as G-code (G1, G2, G3 with X Y and I J), and its offset to one side.
# Program coordinates, Y not flipped. Offsets are signed: positive to the left of the direction of the path.

EPS = 1e-6 # points closer than this are the same point
ARC_TOLERANCE = 0.01 # largest difference between the radius at the start and at the end of an arc
CLOSE_TOLERANCE = 1e-3 # a path that ends in an arc this close to its start is closed (rounding of the G-code)
CIRCLE_TOLERANCE = 1e-3 # between the centers and radii of arcs that are one circle
TANGENT_TURN = 0.01 # corners with a smaller turn (radians) count as tangent, rounded coordinates never are exactly
IN_LINE = np.cos(np.radians(1)) # cosine of the largest angle between two edges that are in line across a gap


class PathError(ValueError):
    """
    A path that can't be read or offset. line: number of the line of the path text (1 = first), None if unknown.
    key: the parameter to change, None for the default of the caller
    """
    def __init__(self, text, line = None, key = None):
        super().__init__(text)
        self.text = text
        self.line = line
        self.key = key


def left_normal(vector):
    return np.array([-vector[1], vector[0]])


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def norm(vector):
    # length of a 2D vector (much faster than np.linalg.norm for one vector)
    return math.hypot(vector[0], vector[1])


def unit(vector):
    return vector / norm(vector)


def number(value, decimals = 4):
    # number for G-code: at most 4 decimals, no trailing zeros
    text = f"{value:.{decimals}f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


class Segment:
    """A line (center None) or an arc around center, counter-clockwise if ccw (G3), else clockwise (G2)."""
    def __init__(self, start, end, center = None, ccw = True, line = None):
        self.start = np.asarray(start, dtype=float)
        self.end = np.asarray(end, dtype=float)
        self.center = None if center is None else np.asarray(center, dtype=float)
        self.ccw = ccw
        self.line = line # line of the path text, for error messages

    def is_arc(self):
        return self.center is not None

    def radius(self):
        return norm(self.start - self.center)

    def full_circle(self):
        return self.is_arc() and norm(self.end - self.start) < EPS

    def angle(self, point):
        return math.atan2(point[1] - self.center[1], point[0] - self.center[0])

    def sweep(self):
        # angle of the arc in its own direction, 0 to 2 pi
        if self.full_circle():
            return 2 * np.pi
        turn = self.angle(self.end) - self.angle(self.start)
        return (turn if self.ccw else -turn) % (2 * np.pi)

    def length(self):
        if self.is_arc():
            return self.radius() * self.sweep()
        return norm(self.end - self.start)

    def tangent(self, point):
        # direction of travel at a point of the segment
        if not self.is_arc():
            return unit(self.end - self.start)
        radial = unit(point - self.center)
        return left_normal(radial) if self.ccw else -left_normal(radial)

    def tangent_start(self):
        return self.tangent(self.start)

    def tangent_end(self):
        return self.tangent(self.end)

    def position(self, point, at_end = False):
        # distance along the segment from its start to a point on it (or on its extension)
        if not self.is_arc():
            return np.dot(point - self.start, unit(self.end - self.start))
        turn = self.angle(point) - self.angle(self.start)
        turn = (turn if self.ccw else -turn) % (2 * np.pi)
        if self.full_circle(): # its end is its start
            if at_end and turn < EPS:
                turn = 2 * np.pi
            elif not at_end and turn > 2 * np.pi - EPS:
                turn = 0
        elif turn > np.pi + self.sweep() / 2:
            turn -= 2 * np.pi # just before the start
        return self.radius() * turn

    def offset(self, distance):
        # the segment moved by distance to the left of its direction (negative: to the right)
        if not self.is_arc():
            shift = left_normal(unit(self.end - self.start)) * distance
            return Segment(self.start + shift, self.end + shift, line=self.line)
        # left of a counter-clockwise arc is towards its center
        radius = self.radius() + (-distance if self.ccw else distance)
        if radius < EPS:
            raise PathError(tr("The arc of path line {line} has a radius smaller than the offset ({offset}), the tool "
                               "doesn't fit into it.").format(line=self.line, offset=f"{abs(distance):g}"), self.line)
        scale = radius / self.radius()
        return Segment(self.center + (self.start - self.center) * scale, self.center + (self.end - self.center) * scale,
                       self.center, self.ccw, self.line)

    def points(self):
        # polygon of the segment for drawing, from start to end
        if not self.is_arc():
            return np.array([self.start, self.end])
        if self.ccw:
            start = self.angle(self.start)
            return arc(self.center, self.radius(), start, start + self.sweep())
        end = self.angle(self.end)
        return arc(self.center, self.radius(), end, end + self.sweep())[::-1]

    def samples(self, step):
        # points on the segment, at most step apart (fewer on a very long one)
        count = int(min(max(np.ceil(self.length() / step), 1), 1000))
        if not self.is_arc():
            return np.linspace(self.start, self.end, count + 1)
        start = self.angle(self.start)
        angles = np.linspace(start, start + (self.sweep() if self.ccw else -self.sweep()), count + 1)
        return self.center + self.radius() * np.column_stack((np.cos(angles), np.sin(angles)))

    def nearest(self, points):
        # the point of the segment closest to each of the points
        points = np.atleast_2d(points)
        if not self.is_arc():
            along = self.end - self.start
            part = np.clip((points - self.start).dot(along) / np.dot(along, along), 0, 1)
            return self.start + part[:, None] * along
        radial = points - self.center
        turn = np.arctan2(radial[:, 1], radial[:, 0]) - self.angle(self.start)
        turn = (turn if self.ccw else -turn) % (2 * np.pi)
        sweep = self.sweep()
        # beyond the arc its closer end
        turn = np.where(turn <= sweep, turn, np.where(turn - sweep < 2 * np.pi - turn, sweep, 0))
        angle = self.angle(self.start) + (turn if self.ccw else -turn)
        return self.center + self.radius() * np.column_stack((np.cos(angle), np.sin(angle)))

    def gcode(self):
        if not self.is_arc():
            return f"G1 X{number(self.end[0])} Y{number(self.end[1])}"
        i, j = self.center - self.start
        return f"{'G3' if self.ccw else 'G2'} X{number(self.end[0])} Y{number(self.end[1])} I{number(i)} J{number(j)}"

    def reversed(self):
        return Segment(self.end, self.start, self.center, not self.ccw, self.line)

    def transformed(self, function, vector_function):
        # the segment with every point mapped by function, I/J (center - start) by vector_function
        start = function(self.start)
        center = None if self.center is None else start + vector_function(self.center - self.start)
        return Segment(start, function(self.end), center, self.ccw, self.line)

    def with_ends(self, start, end):
        # the segment between new end points. An arc keeps its sweep angle, so it keeps its shape and stays an arc
        # whose ends lie on its circle; a full circle moves with its point
        start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
        if not self.is_arc():
            return Segment(start, end, None, self.ccw, self.line)
        if self.full_circle():
            return Segment(start, end, self.center + (start - self.start), self.ccw, self.line)
        chord = end - start
        length = np.linalg.norm(chord)
        if length < EPS:
            return Segment(start, end, None, self.ccw, self.line) # nothing left of the arc, the path shows the error
        # the center lies on the middle normal of the chord, to the left of it for a ccw arc of less than half a turn
        distance = (length / 2) / np.tan(self.sweep() / 2)
        side = left_normal(chord / length) * (distance if self.ccw else -distance)
        return Segment(start, end, (start + end) / 2 + side, self.ccw, self.line)


class Path:
    """A chain of segments, each one starts where the previous one ends. Closed if the end is the start."""
    def __init__(self, segments):
        self.segments = segments

    @property
    def start(self):
        return self.segments[0].start

    @property
    def end(self):
        return self.segments[-1].end

    def closed(self):
        return bool(norm(self.end - self.start) < EPS)

    def points(self):
        return np.vstack([segment.points() for segment in self.segments])

    def signed_area(self):
        # positive for a counter-clockwise closed path
        points = self.points()
        return 0.5 * np.sum(points[:, 0] * np.roll(points[:, 1], -1) - np.roll(points[:, 0], -1) * points[:, 1])

    def samples(self, step):
        return np.vstack([segment.samples(step) for segment in self.segments])

    def distances(self, points):
        # distance of each point to the path
        return np.min([np.linalg.norm(segment.nearest(points) - points, axis=1) for segment in self.segments], axis=0)

    def started_at(self, point):
        # a closed path that starts at its point closest to point
        candidates = [segment.nearest(point)[0] for segment in self.segments]
        index = int(np.argmin([np.linalg.norm(candidate - point) for candidate in candidates]))
        segment, start = self.segments[index], candidates[index]
        if segment.full_circle():
            return Path([Segment(start, start, segment.center, segment.ccw, segment.line)])
        before, after = self.segments[:index], self.segments[index + 1:]
        if np.linalg.norm(start - segment.start) < 1e-3:
            return Path([segment] + after + before)
        if np.linalg.norm(start - segment.end) < 1e-3:
            return Path(after + before + [segment])
        return Path([Segment(start, segment.end, segment.center, segment.ccw, segment.line)] + after + before
                    + [Segment(segment.start, start, segment.center, segment.ccw, segment.line)])

    def text(self):
        # the path as it is entered: its start point, then one line per segment
        return "\n".join([f"G1 X{number(self.start[0])} Y{number(self.start[1])}"]
                         + [segment.gcode() for segment in self.segments])

    def reversed(self):
        # the same path from its end to its start
        return Path([segment.reversed() for segment in reversed(self.segments)])

    def transformed(self, function, vector_function):
        return Path([segment.transformed(function, vector_function) for segment in self.segments])

    def vertices(self):
        # the start point and the end of each segment, a closed path without its end (it is the start)
        points = [self.start] + [segment.end for segment in self.segments]
        return points[:-1] if self.closed() and len(points) > 1 else points

    def with_vertex(self, index, point):
        # the path with vertex index (of vertices()) moved to point, the segments on both sides of it follow
        segments = list(self.segments)
        point = np.asarray(point, dtype=float)
        if self.closed() and len(segments) == 1:
            return Path([segments[0].with_ends(point, point)]) # a full circle moves as a whole
        before = index - 1 if index > 0 else (len(segments) - 1 if self.closed() else None)
        if before is not None:
            segments[before] = segments[before].with_ends(segments[before].start, point)
        if index < len(segments):
            segments[index] = segments[index].with_ends(point, segments[index].end)
        return Path(segments)

    def circle(self):
        # (center, radius) of a full circle, also one of several arcs, else None
        center, radius = self.segments[0].center, self.segments[0].radius() if self.segments[0].is_arc() else None
        if not self.closed() or any(not s.is_arc() or np.linalg.norm(s.center - center) > CIRCLE_TOLERANCE
                                    or abs(s.radius() - radius) > CIRCLE_TOLERANCE or s.ccw != self.segments[0].ccw
                                    for s in self.segments):
            return None
        return center, radius

    @staticmethod
    def parse(text):
        """
        Reads a path from G-code lines. The first line (G0 or G1) is the start point, every following line is a
        G1 line or a G2/G3 arc with its center at I J relative to its start. A missing X or Y keeps the last value,
        a missing I or J is 0. Empty lines and text after ; are ignored.
        """
        position = None
        segments = []
        for number_, raw in enumerate(text.splitlines(), start=1):
            words = raw.split(";", 1)[0].upper().split()
            if not words:
                continue
            command = words[0]
            if command in ("G00", "G01", "G02", "G03"):
                command = "G" + command[2]
            if command not in ("G0", "G1", "G2", "G3"):
                raise PathError(tr("Path line {line}: \"{word}\" is not G1, G2 or G3.").format(line=number_, word=words[0]),
                                number_)
            values = {}
            for word in words[1:]:
                try:
                    values[word[0]] = float(word[1:])
                except ValueError:
                    raise PathError(tr("Path line {line}: \"{word}\" is not a letter with a number.").format(
                        line=number_, word=word), number_)
                if word[0] not in "XYIJ":
                    raise PathError(tr("Path line {line}: only X, Y, I and J are allowed, not \"{word}\".").format(
                        line=number_, word=word), number_)
            if position is None:
                if command not in ("G0", "G1") or "X" not in values or "Y" not in values:
                    raise PathError(tr("Path line {line}: the first line is the start point, e.g. G1 X0 Y0.").format(
                        line=number_), number_)
                position = np.array([values["X"], values["Y"]])
                continue
            if command == "G0":
                raise PathError(tr("Path line {line}: G0 would interrupt the path, only the first line can be a "
                                   "G0.").format(line=number_), number_)
            end = np.array([values.get("X", position[0]), values.get("Y", position[1])])
            if command == "G1":
                if np.linalg.norm(end - position) < EPS:
                    continue # no movement
                segments.append(Segment(position, end, line=number_))
            else:
                if "I" not in values and "J" not in values:
                    raise PathError(tr("Path line {line}: an arc needs its center as I and J (relative to its "
                                       "start).").format(line=number_), number_)
                center = position + np.array([values.get("I", 0.0), values.get("J", 0.0)])
                radius = np.linalg.norm(position - center)
                if radius < EPS:
                    raise PathError(tr("Path line {line}: the arc has radius 0.").format(line=number_), number_)
                if abs(np.linalg.norm(end - center) - radius) > ARC_TOLERANCE:
                    raise PathError(tr("Path line {line}: the end point isn't on the circle, its distance to the "
                                       "center is {distance} instead of {radius}.").format(
                        line=number_, distance=f"{np.linalg.norm(end - center):g}", radius=f"{radius:g}"), number_)
                # place the end exactly on the circle
                end = center + (end - center) * radius / max(np.linalg.norm(end - center), EPS)
                segments.append(Segment(position, end, center, command == "G3", number_))
            position = end
        if not segments:
            raise PathError(tr("The path needs a start point and at least one G1, G2 or G3 move."))
        first, last = segments[0], segments[-1]
        if last.is_arc() and len(segments) > 1 and np.linalg.norm(last.end - first.start) < CLOSE_TOLERANCE:
            last.end = first.start.copy()
        return Path(segments)

    def offset(self, distance):
        """
        The path moved by distance to the left (negative: right), as one path. Where the path turns away from the
        offset side the gap is closed with an arc around the corner (G2/G3). Parts that would come closer to the
        path than the distance are cut away where they cross: inside corners, segments too short for the offset and
        far apart parts of the path that come close to each other. Raises a PathError if nothing is left, if an open
        path loses its start or end or breaks into pieces, or if a closed path splits into several loops.
        """
        paths = self.offsets(distance)
        if not paths:
            raise PathError(tr("The offset ({offset}) is too large for the path, there is no room for the tool beside "
                               "it.").format(offset=f"{abs(distance):g}"))
        if len(paths) > 1:
            raise PathError(tr("{distance} beside the path it splits into {count} separate parts.").format(
                distance=f"{abs(distance):g}", count=len(paths)))
        return paths[0]

    def offsets(self, distance):
        """
        The path moved by distance to the left (negative: right): an open path as a list with one path from the start
        to the end, a closed path as all closed loops that are left, possibly none. Like a tool that keeps the
        distance to the whole path, see offset().
        """
        if abs(distance) < EPS:
            return [copy.deepcopy(self)]
        try:
            # usually nothing vanishes and no part comes too close, then this is the same and much faster
            simple = self.simple_offset(distance)
            if self.clear_of(simple, distance):
                return [simple]
        except PathError:
            pass
        raw = self.raw_offset(distance)
        pieces = split_at_crossings(raw, self.too_close(raw, distance))
        if not pieces:
            return []
        middles = np.array([middle(piece) for piece, _ in pieces])
        valid = self.distances(middles) >= abs(distance) - OFFSET_TOLERANCE
        if self.closed():
            return [Path(loop) for loop in chain_loops(pieces, valid)]
        return [Path(self.open_chain(pieces, valid, middles, distance))]

    def simple_offset(self, distance):
        """
        The offset when no part of it vanishes: each segment moved, joined with an arc around the corners where the
        path turns away from the offset side and cut where the segments cross at the others. Raises a PathError if
        a segment would vanish or turn around. Doesn't check far apart parts of the path, see clear_of().
        """
        moved = [segment.offset(distance) for segment in self.segments]
        reference = copy.deepcopy(moved) # the untrimmed segments, to check that trimming doesn't turn them around
        closed = self.closed()
        joins = [None] * len(moved) # join arc after segment index
        count = len(moved) if closed else len(moved) - 1
        for index in range(count):
            following = (index + 1) % len(moved)
            a, b = moved[index], moved[following]
            corner = self.segments[index].end
            ta = self.segments[index].tangent_end()
            tb = self.segments[following].tangent_start()
            turn = cross(ta, tb)
            if abs(turn) < TANGENT_TURN:
                if np.dot(ta, tb) < 0:
                    raise PathError(tr("The path turns back on itself at the end of path line {line}, it can't be "
                                       "offset there.").format(line=self.segments[index].line), self.segments[index].line)
                if a is not b: # tangent: the offset points are (nearly) the same
                    a.end = (a.end + b.start) / 2
                    b.start = a.end.copy()
                continue
            if turn * distance < 0:
                # the path turns away from the offset side: arc around the corner, in the direction the path turns
                joins[index] = Segment(a.end, b.start, corner, turn > 0, self.segments[index].line)
            else:
                point = closest_intersection(a, b, corner)
                if point is None:
                    raise PathError(tr("The offset ({offset}) doesn't fit at the end of path line {line}.").format(
                        offset=f"{abs(distance):g}", line=self.segments[index].line), self.segments[index].line)
                a.end = point
                b.start = point.copy()
        slack = EPS + TANGENT_TURN * abs(distance) # how far a tangent corner can move the ends
        for segment, original in zip(moved, reference):
            begin = original.position(segment.start)
            finish = original.position(segment.end, at_end=True)
            if not (-slack <= begin < finish - EPS and finish <= original.length() + slack):
                raise PathError(tr("The offset ({offset}) is too large for path line {line}, that part of the path "
                                   "would vanish.").format(offset=f"{abs(distance):g}", line=segment.line), segment.line)
        result = []
        for segment, join in zip(moved, joins):
            result.append(segment)
            if join is not None:
                result.append(join)
        return Path(result)

    def clear_of(self, offset, distance):
        # True if no part of the offset comes closer to the path than the distance: points along it, and the corners
        # of the path, which reach into an offset between them
        tolerance = abs(distance) - OFFSET_TOLERANCE
        corners = np.array(self.vertices() + [segment.end for segment in self.segments])
        return bool(self.distances(offset.samples(CLEAR_SAMPLE)).min() >= tolerance
                    and offset.distances(corners).min() >= tolerance)

    def too_close(self, raw, distance):
        # for each segment of the raw offset: True if all of it is closer to the path than the distance, then it
        # needs no crossings. The distance changes at most as much as the position, so points step apart that are
        # step / 2 closer than the distance prove it
        counts = [int(min(max(np.ceil(segment.length() / CLEAR_SAMPLE), 2), 50)) for segment in raw]
        points = np.vstack([segment.samples(segment.length() / count) for segment, count in zip(raw, counts)])
        gaps = self.distances(points) - abs(distance) + OFFSET_TOLERANCE
        result, first = [], 0
        for segment, count in zip(raw, counts):
            # samples() gives count + 1 points unless the segment is very long
            number = len(segment.samples(segment.length() / count))
            result.append(bool(np.max(gaps[first:first + number]) + segment.length() / count / 2 < 0))
            first += number
        return result

    def raw_offset(self, distance):
        # every segment moved by distance, joined in path order: around outside corners with an arc, at inside corners
        # cut where they cross, or where that point isn't on both of them (a segment vanishes) with a line back to the
        # next one (cut away later). An arc smaller than the distance becomes a line between the moved ends, which
        # lies closer to the path than the distance as well
        closed = self.closed()
        moved = []
        collapsed = set()
        for index, segment in enumerate(self.segments):
            if segment.is_arc() and segment.radius() + (-distance if segment.ccw else distance) < EPS:
                start = segment.start + left_normal(segment.tangent_start()) * distance
                end = segment.end + left_normal(segment.tangent_end()) * distance
                moved.append(Segment(start, end, line=segment.line) if np.linalg.norm(end - start) > EPS else None)
                collapsed.add(index)
            else:
                moved.append(segment.offset(distance))
        reference = copy.deepcopy(moved) # before cutting
        joins = [None] * len(moved) # join after segment index
        cuts = {} # inside corner index: the point where the segments before and after it cross
        count = len(moved) if closed else len(moved) - 1
        for index in range(count):
            following = (index + 1) % len(moved)
            original = self.segments[index]
            ta = original.tangent_end()
            tb = self.segments[following].tangent_start()
            turn = cross(ta, tb)
            end_a = original.end + left_normal(ta) * distance
            start_b = original.end + left_normal(tb) * distance
            if abs(turn) < TANGENT_TURN:
                if np.dot(ta, tb) < 0:
                    raise PathError(tr("The path turns back on itself at the end of path line {line}, it can't be "
                                       "offset there.").format(line=original.line), original.line)
                a, b = moved[index], moved[following]
                if a is not None and b is not None and a is not b: # the offset points are (nearly) the same
                    a.end = (a.end + b.start) / 2
                    b.start = a.end.copy()
                continue
            if turn * distance < 0:
                # the path turns away from the offset side: arc around the corner, in the direction the path turns
                joins[index] = Segment(end_a, start_b, original.end, turn > 0, original.line)
                continue
            joins[index] = Segment(end_a, start_b, line=original.line)
            a, b = reference[index], reference[following]
            if index in collapsed or following in collapsed or a is None or b is None:
                continue
            point = closest_intersection(a, b, original.end)
            if (point is not None and -EPS <= a.position(point, at_end=True) <= a.length() + EPS
                    and -EPS <= b.position(point) <= b.length() + EPS):
                cuts[index] = point
        # a segment cut at both ends so that it would turn around vanishes: it is joined with lines instead
        changed = True
        while changed:
            changed = False
            for index, segment in enumerate(reference):
                before = (index - 1) % len(moved) if closed or index > 0 else None
                if before in cuts and index in cuts and before != index and (
                        segment.position(cuts[before]) >= segment.position(cuts[index], at_end=True) - EPS):
                    del cuts[before], cuts[index]
                    changed = True
        for index, point in cuts.items():
            moved[index].end = point
            moved[(index + 1) % len(moved)].start = point.copy()
            joins[index] = None
        raw = []
        for segment, join in zip(moved, joins):
            for part in (segment, join):
                if part is not None and (part.full_circle() or np.linalg.norm(part.end - part.start) > EPS):
                    raw.append(part)
        return raw

    def open_chain(self, pieces, valid, middles, distance):
        # the pieces of an open path's offset from its start to its end
        def blocked(index):
            # error for the invalid piece index: the tool would cut into the part of the path closest to it
            near = min(self.segments, key=lambda segment: np.linalg.norm(segment.nearest(middles[index])[0]
                                                                         - middles[index]))
            where = pieces[index][0].line
            return PathError(tr("The offset ({offset}) doesn't fit beside path line {line}: the tool would cut into "
                                "path line {other}.").format(offset=f"{abs(distance):g}", line=where, other=near.line),
                             where)

        if not valid[0]:
            raise blocked(0)
        if not valid[-1]:
            raise blocked(len(pieces) - 1)
        starts = np.array([piece.start for piece, _ in pieces])
        chain = []
        used = set()
        current = 0
        while True:
            used.add(current)
            chain.append(current)
            if current == len(pieces) - 1:
                return joined(pieces, chain)
            following = next_piece(pieces, starts, valid, used, current, None)
            if following is None:
                # the next invalid piece shows where
                after = next((k for k in range(current + 1, len(pieces)) if not valid[k]), current)
                raise blocked(after)
            current = following


OFFSET_TOLERANCE = 1e-3 # a piece of the offset this much closer to the path than the distance still counts
TOUCH = OFFSET_TOLERANCE # two crossings with this little space between the segments are a touch, not cut there
CLEAR_SAMPLE = 0.5 # distance of the points of an offset that are checked against the path
JOIN_TOLERANCE = 1e-5 # ends of pieces closer than this are connected
GAP_TOLERANCE = 0.01 # where three crossings almost meet, pieces this far apart are joined with a line


def point_at(segment, along):
    # the point at a distance along a segment from its start
    if not segment.is_arc():
        return segment.start + unit(segment.end - segment.start) * along
    turn = along / segment.radius()
    angle = segment.angle(segment.start) + (turn if segment.ccw else -turn)
    return segment.center + segment.radius() * np.array([np.cos(angle), np.sin(angle)])


def middle(segment):
    return point_at(segment, segment.length() / 2)


def bounds(segment):
    # (x min, y min, x max, y max) of a segment
    points = [segment.start, segment.end]
    if segment.is_arc():
        r = segment.radius()
        for k in range(4): # the points of the circle furthest in x and y that are part of the arc
            point = segment.center + r * np.array([np.cos(k * np.pi / 2), np.sin(k * np.pi / 2)])
            if segment.full_circle() or 0 <= segment.position(point) <= segment.length():
                points.append(point)
    points = np.array(points)
    return np.concatenate([points.min(axis=0), points.max(axis=0)])


def gap(point, segment):
    # distance of a point from the line or circle of a segment
    if segment.is_arc():
        return abs(norm(point - segment.center) - segment.radius())
    return abs(cross(unit(segment.end - segment.start), point - segment.start))


def crossings(a, b, box_a, box_b):
    # points where segments a and b cross, with their distance along a and along b. Two crossings with almost no
    # space between the segments are a touch, they aren't returned
    if not a.is_arc() and not b.is_arc():
        da, db = unit(a.end - a.start), unit(b.end - b.start)
        denominator = cross(da, db)
        if abs(denominator) < 1e-12:
            return []
        candidates = [a.start + cross(b.start - a.start, db) / denominator * da]
    elif a.is_arc() and b.is_arc():
        candidates = circle_circle(a.center, a.radius(), b.center, b.radius())
    else:
        line, circle_ = (a, b) if b.is_arc() else (b, a)
        candidates = line_circle(line.start, unit(line.end - line.start), circle_.center, circle_.radius())
    low, high = np.maximum(box_a[:2], box_b[:2]) - EPS, np.minimum(box_a[2:], box_b[2:]) + EPS
    result = []
    for point in candidates:
        if not (np.all(point >= low) and np.all(point <= high)):
            continue
        along_a, along_b = a.position(point), b.position(point)
        if -EPS <= along_a <= a.length() + EPS and -EPS <= along_b <= b.length() + EPS:
            result.append((point, along_a, along_b))
    if len(result) == 2 and gap(point_at(a, (result[0][1] + result[1][1]) / 2), b) < TOUCH:
        return []
    return result


def split_at_crossings(raw, skip):
    # the segments of a raw offset cut where they cross each other: list of (piece, index of its raw segment).
    # skip: True for the segments that are dropped anyway, they aren't cut
    count = len(raw)
    cuts = [[] for _ in raw] # (distance along the segment, point)
    if count > 1:
        box = np.array([bounds(segment) for segment in raw])
        keep = ~np.array(skip)
        overlap = ((box[:, None, 0] <= box[None, :, 2] + EPS) & (box[None, :, 0] <= box[:, None, 2] + EPS)
                   & (box[:, None, 1] <= box[None, :, 3] + EPS) & (box[None, :, 1] <= box[:, None, 3] + EPS)
                   & keep[:, None] & keep[None, :])
        for i, j in zip(*np.nonzero(np.triu(overlap, 1))):
            for point, along_i, along_j in crossings(raw[i], raw[j], box[i], box[j]):
                cuts[i].append((along_i, point))
                cuts[j].append((along_j, point))
    pieces = []
    for index, segment in enumerate(raw):
        length = segment.length()
        points = [segment.start]
        last = 0.0
        for along, point in sorted(cuts[index], key=lambda cut: cut[0]):
            if along - last > JOIN_TOLERANCE and length - along > JOIN_TOLERANCE:
                points.append(point)
                last = along
        points.append(segment.end)
        for start, end in zip(points, points[1:]):
            pieces.append((Segment(start, end, segment.center, segment.ccw, segment.line), index))
    return pieces


def next_piece(pieces, starts, valid, used, current, first):
    # the valid piece that continues the offset after piece current: the following one of the same raw path if
    # possible (it doesn't cross there), else one that starts where current ends. starts: the start points of the
    # pieces. first: the start of a closed loop, which ends it
    end = pieces[current][0].end

    def free(k):
        return valid[k] and (k not in used or k == first)

    following = (current + 1) % len(pieces)
    if free(following) and norm(starts[following] - end) < JOIN_TOLERANCE:
        return following
    gaps = np.linalg.norm(starts - end, axis=1)
    candidates = [int(k) for k in np.nonzero(gaps < JOIN_TOLERANCE)[0] if free(k)]
    if first in candidates:
        return first
    if candidates:
        return candidates[0]
    # crossings computed a little apart from each other
    candidates = [int(k) for k in np.nonzero(gaps < GAP_TOLERANCE)[0] if free(k)]
    return min(candidates, key=lambda k: gaps[k]) if candidates else None


def joined(pieces, chain, closed = False):
    # the segments of a chain of piece indices, the parts of one raw segment that follow each other joined again
    groups = []
    for index in chain:
        if groups and groups[-1][-1] + 1 == index and pieces[index][1] == pieces[index - 1][1]:
            groups[-1].append(index)
        else:
            groups.append([index])
    if closed and len(groups) > 1 and groups[-1][-1] + 1 == groups[0][0] and pieces[groups[0][0]][1] == pieces[groups[-1][-1]][1]:
        groups[0] = groups.pop() + groups[0] # the loop starts in the middle of a raw segment
    segments = []
    for group in groups:
        first, last = pieces[group[0]][0], pieces[group[-1]][0]
        if segments and np.linalg.norm(first.start - segments[-1].end) > JOIN_TOLERANCE:
            segments.append(Segment(segments[-1].end, first.start, line=first.line)) # see GAP_TOLERANCE
        segments.append(Segment(first.start, last.end, first.center, first.ccw, first.line))
    if closed and np.linalg.norm(segments[0].start - segments[-1].end) > JOIN_TOLERANCE:
        segments.append(Segment(segments[-1].end, segments[0].start, line=segments[0].line))
    return segments


def chain_loops(pieces, valid):
    # the closed loops of the valid pieces of a closed path's offset
    starts = np.array([piece.start for piece, _ in pieces])
    loops = []
    used = set()
    for first in range(len(pieces)):
        if not valid[first] or first in used:
            continue
        chain = []
        current = first
        while True:
            used.add(current)
            chain.append(current)
            following = next_piece(pieces, starts, valid, used, current, first)
            if following is None:
                raise PathError(tr("The offset of the path couldn't be calculated: a part of it doesn't close."))
            if following == first:
                break
            current = following
        loops.append(joined(pieces, chain, True))
    return loops


def closed_polygons(path, distance):
    """
    The closed path moved by distance to the left as polygons. Unlike Path.offset parts of it can vanish or split up.
    They run in the direction of the path, holes against it.
    """
    ccw = path.signed_area() > 0
    area = CrossSection([path.points()], fillrule=FillRule.EvenOdd)
    area = area.offset(-distance if ccw else distance, circular_segments=180).simplify(0.002)
    return [polygon if ccw else polygon[::-1] for polygon in area.to_polygons()]


def closed_offset(path, distance):
    # closed_polygons as paths of lines
    return [path for path in map(polygon_path, closed_polygons(path, distance)) if path is not None]


def polygon_path(polygon):
    # the closed path of lines along a polygon, None if nothing is left of it
    points = [polygon[0]]
    for point in polygon[1:]:
        if np.linalg.norm(point - points[-1]) > 1e-3 and np.linalg.norm(point - points[0]) > 1e-3:
            points.append(point)
    return Path([Segment(a, b) for a, b in zip(points, points[1:] + points[:1])]) if len(points) > 2 else None


def line_circle(point, direction, center, radius):
    # intersections of the infinite line point + t * direction with a circle
    offset = point - center
    b = np.dot(offset, direction)
    c = np.dot(offset, offset) - radius ** 2
    discriminant = b * b - c
    if discriminant < -EPS:
        return []
    root = np.sqrt(max(discriminant, 0))
    return [point + (-b - root) * direction, point + (-b + root) * direction]


def circle_circle(center_a, radius_a, center_b, radius_b):
    distance = norm(center_b - center_a)
    if distance < EPS:
        return []
    along = (radius_a ** 2 - radius_b ** 2 + distance ** 2) / (2 * distance)
    height_squared = radius_a ** 2 - along ** 2
    if height_squared < -EPS:
        return []
    height = np.sqrt(max(height_squared, 0))
    direction = (center_b - center_a) / distance
    base = center_a + along * direction
    return [base + height * left_normal(direction), base - height * left_normal(direction)]


def closest_intersection(a, b, near):
    # point where segment a crosses segment b (both extended to full lines and circles), the one closest to near
    if not a.is_arc() and not b.is_arc():
        da, db = unit(a.end - a.start), unit(b.end - b.start)
        denominator = cross(da, db)
        if abs(denominator) < 1e-12:
            return None
        t = cross(b.start - a.start, db) / denominator
        return a.start + t * da
    if a.is_arc() and b.is_arc():
        points = circle_circle(a.center, a.radius(), b.center, b.radius())
    else:
        line, circle_ = (a, b) if b.is_arc() else (b, a)
        points = line_circle(line.start, unit(line.end - line.start), circle_.center, circle_.radius())
    if not points:
        return None
    return min(points, key=lambda point: np.linalg.norm(point - near))


def in_line(before, after):
    # whether a straight line goes on from one segment to the other across a gap
    gap = after.start - before.end
    if np.linalg.norm(gap) < 1e-6:
        return False
    direction = unit(gap)
    return bool(before.tangent_end() @ direction > IN_LINE and after.tangent_start() @ direction > IN_LINE)


def merged(segments):
    # straight pieces in line as one
    result = [segments[0]]
    for segment in segments[1:]:
        last = result[-1]
        if not last.is_arc() and not segment.is_arc() and last.tangent_end() @ segment.tangent_start() > 1 - 1e-10:
            result[-1] = Segment(last.start, segment.end)
        else:
            result.append(segment)
    return result


def beyond_ends(path, distance):
    # an open path made longer at both ends, so that the cutter goes down and up beside the part
    start, end = path.segments[0], path.segments[-1]
    return Path(merged([Segment(start.start - start.tangent_start() * distance, start.start), *path.segments,
                        Segment(end.end, end.end + end.tangent_end() * distance)]))
