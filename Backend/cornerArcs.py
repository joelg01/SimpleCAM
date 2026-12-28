import math

import numpy as np

from Backend.cycleMoves import corner_radii
from Backend.profilePath import OFFSET_TOLERANCE, Path, Segment, cross, left_normal


# Inside corners between two lines in the roughing of Mill Profile: a tool that runs straight into one is suddenly
# engaged on both sides. The passes go around it on an arc instead, each pass with a radius one side step larger than
# the pass before (arcs around the same center, so the cut stays as wide as on the straight parts). The material this
# leaves in the corner is removed with smaller and smaller arcs, usually in the last pass, like in the Polygon Pocket.
# Corners next to an arc of the path stay sharp.

MIN_TURN = math.radians(15) # a smaller turn hardly changes the engagement
MAX_TURN = math.radians(150)
MIN_RADIUS = 0.05 # a smaller arc isn't worth it


class Corner:
    """An inside corner of a pass, between the segments index and index + 1 of its path."""
    def __init__(self, index, a, b, sign):
        self.index = index
        self.point = a.end
        self.ta, self.tb = a.tangent_end(), b.tangent_start()
        self.half = abs(math.atan2(cross(self.ta, self.tb), np.dot(self.ta, self.tb))) / 2
        self.sign = sign # +1: turns left
        self.limit = 0.0 # largest radius that fits
        self.radius = 0.0 # of the arc the pass goes around the corner
        self.end = 0.0 # the radius it is cleared to before the pass goes on, at most radius

    def tangent_points(self, radius):
        length = radius * math.tan(self.half)
        return self.point - self.ta * length, self.point + self.tb * length

    def arc(self, radius):
        start, end = self.tangent_points(radius)
        return Segment(start, end, start + left_normal(self.ta) * self.sign * radius, self.sign > 0)

    def matches(self, other, distance):
        # whether other is the same corner in a pass distance further away
        return (np.dot(self.ta, other.ta) > 0.999 and np.dot(self.tb, other.tb) > 0.999
                and np.linalg.norm(self.point - other.point) <= distance / math.cos(self.half) + 0.05)


def find_corners(tool_path, profile, side, distance, largest):
    """
    The inside corners of a pass, with the largest radius that fits: the arc needs room on both lines, and the way
    across it must stay clear of the whole profile. largest(half): the largest radius that is of use.
    side: +1 if the tool is on the left of the profile, distance: of the tool center from the profile
    """
    segments = tool_path.segments
    corners = []
    for index, (a, b) in enumerate(zip(segments, segments[1:])):
        if a.is_arc() or b.is_arc():
            continue
        corner = Corner(index, a, b, side)
        turn = cross(corner.ta, corner.tb) * side
        if turn > 0 and MIN_TURN <= 2 * corner.half <= MAX_TURN:
            corners.append(corner)
    if not corners:
        return corners
    indices = {corner.index for corner in corners}
    tries, points = [], []
    for corner in corners:
        # two corners share the line between them
        before = segments[corner.index].length() * (0.49 if corner.index - 1 in indices else 0.98)
        after = segments[corner.index + 1].length() * (0.49 if corner.index + 1 in indices else 0.98)
        radius = min(min(before, after) / math.tan(corner.half), largest(corner.half))
        for part in (1, 0.5, 0.25):
            if radius * part >= MIN_RADIUS:
                arc = corner.arc(radius * part)
                tries.append((corner, radius * part))
                points.append(np.vstack((arc.samples(arc.length() / 8)[:9], np.linspace(arc.start, arc.end, 9))))
    if tries:
        counts = np.cumsum([len(p) for p in points])[:-1]
        gaps = np.split(profile.distances(np.vstack(points)), counts)
        for (corner, radius), gap in zip(tries, gaps):
            if gap.min() >= distance - OFFSET_TOLERANCE:
                corner.limit = max(corner.limit, radius)
    return corners


def first_radius(half, step):
    # of the outermost pass where nothing is beyond the material: it touches both sides one after the other
    return step / (1 - math.cos(half))


def join_corners(corners, before, step, outermost):
    """
    Sets the radii of a pass. before: the corners of the passes cut before it, step further away (their radii are set),
    outermost: function of half with the radius of a corner no pass was cut before
    """
    for corner in corners:
        same = [other for other in before if corner.matches(other, step)]
        if same:
            wanted = min(other.end for other in same) + step
        else:
            wanted = outermost(corner.half)
        corner.radius = min(wanted, corner.limit)
        if corner.radius < MIN_RADIUS:
            corner.radius = 0.0
        corner.end = corner.radius
    for other in before:
        # what the next pass doesn't go around has to be cleared before it
        same = [corner.radius for corner in corners if corner.matches(other, step)]
        other.end = min([other.end] + same) if same else 0.0


def rounded(tool_path, corners):
    # the path of the pass with the arcs instead of the corners
    return Path([segment for _, segment in moves(tool_path, corners, 0, 0, False)])


def moves(tool_path, corners, step, r_tool, clear = True):
    """
    The pass as (feed, Segment): around the corners on their radius and, if clear, each corner cleared with smaller arcs
    down to its end. feed: ROUGH, CORNER (the outside of the tool is faster on these arcs) or TRAVEL
    """
    by_index = {corner.index: corner for corner in corners if corner.radius > 0}
    result = []

    def line(feed, end):
        nonlocal position
        if np.linalg.norm(end - position) > 1e-4:
            result.append((feed, Segment(position, end)))
            position = end

    def around(corner, radius):
        nonlocal position
        if radius > 0:
            arc = corner.arc(radius)
            line("CORNER", arc.start)
            result.append(("CORNER", arc))
            position = arc.end
        else:
            line("CORNER", corner.point)

    position = tool_path.start
    for index, segment in enumerate(tool_path.segments):
        corner = by_index.get(index)
        if corner is None:
            if index - 1 in by_index: # a line, already partly done
                line("ROUGH", segment.end)
            else:
                result.append(("ROUGH", segment))
                position = segment.end
            continue
        line("ROUGH", corner.tangent_points(corner.radius)[0])
        around(corner, corner.radius)
        if clear and corner.end < corner.radius:
            previous = corner.radius
            for radius in corner_radii(corner.radius, corner.end, corner.half, step, r_tool):
                start, end = corner.tangent_points(previous)
                line("TRAVEL", start) # straight through the cleared area
                around(corner, radius)
                line("CORNER", end) # to where the previous arc has cut
                previous = radius
    return result


def gcode(pass_moves):
    # the lines of moves(), they begin and end with the feed ROUGH
    lines = []
    current = "ROUGH"
    for feed, segment in pass_moves:
        if feed != current:
            lines.append(f"Mill_Profile_Feed TYPE={feed}")
            current = feed
        lines.append(segment.gcode())
    if current != "ROUGH":
        lines.append("Mill_Profile_Feed TYPE=ROUGH")
    return lines
