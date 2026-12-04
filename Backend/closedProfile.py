import math

import numpy as np

from Backend.profilePath import Path, PathError, Segment, closed_offset, number


# Toolpath of Mill Profile along a closed path. There may be no free space beside the material to go down, so the tool
# enters on a ramp along the path. The material is cut in rings from the outside to the wall.

RAMP_SLOPE = 0.05 # depth per distance of the ramp
MAX_RAMP_LAPS = 40 # a very small ring gets a steeper ramp
MAX_RINGS = 400
DISTANCE_TOLERANCE = 0.03 # a ring closer to the path than this below its distance cuts into another part of it
SAMPLE = 0.5 # distance of the points that are checked


def halved(path):
    # a circle as two halves: with a work offset Klipper may not recognize an arc that ends at its start as a full circle
    segment = path.segments[0]
    if not segment.full_circle():
        return path
    opposite = 2 * segment.center - segment.start
    return Path([Segment(segment.start, opposite, segment.center, segment.ccw, segment.line),
                 Segment(opposite, segment.start, segment.center, segment.ccw, segment.line)])


class Loop:
    """One closed line of a ring. children: the loops of the next ring (further away from the wall) next to it."""
    def __init__(self, path, distance):
        self.path = halved(path)
        self.distance = distance # of the tool center from the profile
        self.children = []
        self.direct = False # the tool can move straight between the starts of this loop and its parent

    def length(self):
        return sum(segment.length() for segment in self.path.segments)


def fits(path, ring, distance):
    return bool(path.distances(ring.samples(SAMPLE)).min() >= abs(distance) - DISTANCE_TOLERANCE)


def ring_paths(path, distance, wall):
    # the closed paths of the tool center at the signed distance from path
    try:
        ring = path.offset(distance)
        if abs(distance) < 1e-6 or fits(path, ring, distance):
            return [ring]
        if wall:
            raise PathError(f"The tool is too wide for a part of the path, {abs(distance):g} mm beside it the tool would "
                            "cut into another part of the path.")
    except PathError:
        if wall:
            raise # simplifying the wall would leave material without a notice
    # parts of the ring vanish, or it splits into several
    return closed_offset(path, distance)


def build_rings(path, side, distance, step, count):
    # the loop at the wall, with the rings up to count - 1 steps away as children
    root = Loop(ring_paths(path, side * distance, True)[0], distance)
    previous = [root]
    for k in range(1, count):
        loops = []
        for ring in ring_paths(path, side * (distance + k * step), False):
            parent = min(previous, key=lambda loop: loop.path.distances(ring.samples(SAMPLE)).min())
            loop = Loop(ring.started_at(parent.path.start), distance + k * step)
            a, b = parent.path.start, loop.path.start
            link = np.linspace(a, b, 20)
            loop.direct = bool(np.linalg.norm(b - a) <= 2 * step + 0.01
                               and path.distances(link).min() >= parent.distance - DISTANCE_TOLERANCE)
            parent.children.append(loop)
            loops.append(loop)
        if not loops:
            break # everything inside is cut
        previous = loops
    return root


def ring_count(width, step):
    # equal steps of at most step over width: (number of steps, step)
    count = math.ceil(width / step - 1e-9)
    if count > MAX_RINGS:
        raise PathError("There are too many side steps. Reduce Stock in XY.", key="STOCK_XY")
    return count, width / max(count, 1)


def closed_toolpath(path, side, distance, z0, stock_z, stock_xy, free, tool, z_save, clearance):
    """
    path: closed Path, side: +1 for material on its left, distance: from the path to the tool center at the wall.
    free: nothing is left beyond stock_xy, else the tool also cuts with its full width.
    """
    r_tool = tool.values["diameter"] / 2
    area = tool.values["cutting_area"]
    step_z = tool.values["step_z"]
    if not free:
        step_z = min(step_z, area / (2 * r_tool)) # the whole tool width is in contact, like in Mill_Slot
    passes_z = math.ceil(stock_z / step_z - 1e-9)
    step_z = stock_z / passes_z
    step_xy = min(area / step_z, r_tool) # at most the radius: rings further apart leave material in the corners
    if free:
        count, step = ring_count(stock_xy, step_xy)
    else: # the slot of the last ring ends at stock_xy
        count, step = ring_count(max(stock_xy - 2 * r_tool, 0), step_xy)
        count += 1
    root = build_rings(path, side, distance, step, count)

    lines = []
    down = False # the tool is at the depth of the pass

    def feed(kind):
        lines.append(f"Mill_Profile_Feed TYPE={kind}")

    def move(point):
        lines.append(f"G1 X{number(point[0])} Y{number(point[1])}")

    def lift():
        nonlocal down
        feed("TRAVEL")
        lines.append(f"G1 Z{number(z_save)}")
        down = False

    def lap(loop):
        lines.extend(segment.gcode() for segment in loop.path.segments)

    def ramp(loop, z):
        nonlocal down
        if down:
            lift()
        else:
            feed("TRAVEL")
        top = min(z_save, z + step_z + clearance)
        move(loop.path.start)
        lines.append(f"G1 Z{number(top)}")
        feed("PLUNGE")
        length = loop.length()
        laps = min(max(math.ceil((top - z) / RAMP_SLOPE / length), 1), MAX_RAMP_LAPS)
        done = 0.0
        for _ in range(laps):
            for segment in loop.path.segments:
                done += segment.length()
                lines.append(f"{segment.gcode()} Z{number(top + (z - top) * done / (laps * length))}")
        feed("ROUGH")
        down = True

    def small(loop):
        # too small for a ramp, cut after its parent
        return loop.direct and not loop.children and loop.length() < np.pi * r_tool

    def cut(loop, z):
        later = [child for child in loop.children if small(child)]
        # the child next to the start comes last, from there the tool stays down
        first = sorted((child for child in loop.children if not small(child)), key=lambda child: child.direct)
        for child in first:
            cut(child, z)
        if first and first[-1].direct:
            move(loop.path.start)
        else:
            ramp(loop, z)
        lap(loop)
        for child in later:
            move(child.path.start)
            lap(child)
            move(loop.path.start)

    for i in range(passes_z):
        if down:
            leave(root, move)
            lift()
        cut(root, z0 + (passes_z - 1 - i) * step_z)
    feed("FINISH")
    lap(root)
    leave(root, move)
    lift()
    return lines


def leave(root, move):
    # away from the wall if there is a ring that was cut next to it
    child = next((child for child in root.children if child.direct), None)
    if child is not None:
        move(child.path.start)
