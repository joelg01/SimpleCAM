import math

import numpy as np

from Backend import cornerArcs
from Backend.profilePath import TANGENT_TURN, Path, PathError, Segment, closed_offset, cross, number
from Backend.i18n import tr


# Toolpath of Mill Profile along a closed path. There may be no free space beside the material to go down, so the tool
# enters on a ramp along the path. The material is cut in rings from the outside to the wall.

RAMP_SLOPE = 0.05 # depth per distance of the ramp
MAX_RAMP_LAPS = 40 # a very small ring gets a steeper ramp
MAX_RINGS = 400
DISTANCE_TOLERANCE = 0.03 # a straight move between rings this much closer to the path than the ring would touch the wall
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
        self.corners = [] # inside corners the roughing goes around on an arc (Backend/cornerArcs.py)
        self.direct = False # the tool can move straight between the starts of this loop and its parent

    def length(self):
        return sum(segment.length() for segment in self.path.segments)

    def small(self, r_tool):
        # too small for a ramp, cut after its parent
        return self.direct and not self.children and self.length() < np.pi * r_tool


def start_beside_corner(ring):
    # a ring that starts in a corner, started in the middle of its longest segment instead: the tool steps from ring to
    # ring at the start, in a corner it would go diagonally into the material there
    first, last = ring.segments[0], ring.segments[-1]
    ta, tb = last.tangent_end(), first.tangent_start()
    if first.full_circle() or (abs(cross(ta, tb)) < TANGENT_TURN and np.dot(ta, tb) > 0):
        return ring
    longest = max(ring.segments, key=lambda segment: segment.length())
    middle = (longest.start + longest.end) / 2
    if longest.is_arc():
        angle = longest.angle(longest.start) + longest.sweep() / 2 * (1 if longest.ccw else -1)
        middle = longest.center + longest.radius() * np.array([np.cos(angle), np.sin(angle)])
    return ring.started_at(middle)


def ring_paths(path, distance, wall):
    # the closed paths of the tool center at the signed distance from path. Parts where the tool doesn't fit are left
    # out, a ring can split into several loops. The wall is exact, the other rings may be lines (much faster)
    try:
        if wall:
            rings = path.offsets(distance)
        else:
            ring = path.simple_offset(distance)
            if not path.clear_of(ring, distance):
                raise PathError("parts of the ring vanish or split")
            rings = [ring]
    except PathError:
        rings = closed_offset(path, distance) # always works
    if wall and not rings:
        raise PathError(tr("The tool doesn't fit anywhere beside the path, its center would be {distance} away from "
                           "it.").format(distance=f"{abs(distance):g}"))
    return rings


def build_rings(path, side, distance, step, count):
    # the loops at the wall (several where the path is too narrow for the tool), with the rings up to count - 1 steps
    # away as children
    roots = [Loop(start_beside_corner(ring), distance) for ring in ring_paths(path, side * distance, True)]
    previous = roots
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
    return roots


def plan_corners(loop, path, side, step, last, r_tool):
    # the arcs in the inside corners of a loop and the loops cut before it. last: distance of the outermost ring, nothing
    # is beyond it. A ring inside of it without a ring before (the middle of a pocket) stays sharp
    def outermost(half):
        return cornerArcs.first_radius(half, step) if loop.distance > last - step / 2 else 0.0

    before = [child for child in loop.children if not child.small(r_tool)]
    for child in before:
        plan_corners(child, path, side, step, last, r_tool)
    loop.corners = cornerArcs.find_corners(
        loop.path, path, side, loop.distance,
        lambda half: last - loop.distance + cornerArcs.first_radius(half, step))
    cornerArcs.join_corners(loop.corners, [corner for child in before for corner in child.corners], step, outermost)


def ring_count(width, step):
    # equal steps of at most step over width: (number of steps, step)
    count = math.ceil(width / step - 1e-9)
    if count > MAX_RINGS:
        raise PathError(tr("There are too many side steps. Reduce Stock in XY."), key="STOCK_XY")
    return count, width / max(count, 1)


def closed_toolpath(path, side, distance, z0, stock_z, stock_xy, free, tool, z_save, clearance, allowance = 0.0,
                    finish_passes = 1):
    """
    path: closed Path, side: +1 for material on its left, distance: from the path to the tool center at the wall.
    free: nothing is left beyond stock_xy, else the tool also cuts with its full width.
    allowance: the rings stop this far from the wall, finish_passes laps at the wall take it off after all of them.
    """
    r_tool = tool.values["diameter"] / 2
    area = tool.values["cutting_area"]
    step_z = tool.values["step_z"]
    if not free:
        step_z = min(step_z, area / (2 * r_tool)) # the whole tool width is in contact, like in Mill_Slot
    passes_z = math.ceil(stock_z / step_z - 1e-9)
    step_z = stock_z / passes_z
    step_xy = min(area / step_z, r_tool) # at most the radius: rings further apart leave material in the corners
    rough_xy = stock_xy - allowance
    if free:
        count, step = ring_count(rough_xy, step_xy)
    else: # the slot of the last ring ends at stock_xy
        count, step = ring_count(max(rough_xy - 2 * r_tool, 0), step_xy)
        count += 1
    roots = build_rings(path, side, distance + allowance, step, count)
    # in solid material the depth steps are made for the full width of the tool, there the corners need no arcs
    for root in roots if free else []:
        plan_corners(root, path, side, step, distance + allowance + (count - 1) * step, r_tool)
        for corner in root.corners:
            corner.end = 0.0 # nothing is cut after it, so it clears its corners
    walls = finishing_walls(path, side, distance, roots, allowance, r_tool) if allowance > 0 else {}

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

    def rough(loop):
        lines.extend(cornerArcs.gcode(cornerArcs.moves(loop.path, loop.corners, step, r_tool)))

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
        ring = cornerArcs.rounded(loop.path, loop.corners)
        length = sum(segment.length() for segment in ring.segments)
        laps = min(max(math.ceil((top - z) / RAMP_SLOPE / length), 1), MAX_RAMP_LAPS)
        done = 0.0
        for _ in range(laps):
            for segment in ring.segments:
                done += segment.length()
                lines.append(f"{segment.gcode()} Z{number(top + (z - top) * done / (laps * length))}")
        feed("ROUGH")
        down = True

    def cut(loop, z):
        later = [child for child in loop.children if child.small(r_tool)]
        # the child next to the start comes last, from there the tool stays down
        first = sorted((child for child in loop.children if not child.small(r_tool)), key=lambda child: child.direct)
        for child in first:
            cut(child, z)
        if first and first[-1].direct:
            move(loop.path.start)
        else:
            ramp(loop, z)
        rough(loop)
        for child in later:
            move(child.path.start)
            lap(child)
            move(loop.path.start)

    for index, root in enumerate(roots): # each wall loop (several where the path is too narrow for the tool) on its own
        for i in range(passes_z):
            if down:
                leave(root, move)
                lift()
            cut(root, z0 + (passes_z - 1 - i) * step_z)
        if allowance <= 0:
            # the roughing ends at the wall, the finishing laps follow it
            feed("FINISH")
            for _ in range(finish_passes):
                lap(root)
            leave(root, move)
            lift()
        elif index < len(roots) - 1:
            leave(root, move)
            lift()
    if allowance > 0:
        # the walls after all roughing: a wall loop can join several roughed areas. The tool goes down where the
        # roughing of the nearest one has cut, starts with the loop where it is closest and comes back there
        last = roots[-1] # the tool is still down at its start
        for root in sorted(walls, key=lambda root: root is not last):
            if root is not last or down is False:
                feed("TRAVEL")
                move(root.path.start)
                lines.append(f"G1 Z{number(z0 + clearance)}")
                feed("PLUNGE")
                lines.append(f"G1 Z{number(z0)}")
                down = True
            for wall in walls[root]:
                feed("FINISH")
                move(wall.path.start)
                for _ in range(finish_passes):
                    lap(wall)
                move(root.path.start)
            leave(root, move)
            lift()
        if down:
            leave(last, move)
            lift()
    return lines


def finishing_walls(path, side, distance, roots, allowance, r_tool):
    # {root: the loops at the wall finished from its start} for a roughing that stopped allowance from the wall. Each
    # wall loop goes to the roughing ring closest to it. Where the wall goes far beyond the roughing (a notch the tool
    # with the allowance didn't fit into), the finishing would cut there with its full width: that is an error
    walls = {}
    for ring in ring_paths(path, side * distance, True):
        points = ring.samples(SAMPLE)
        gap = np.min([root.path.distances(points) for root in roots], axis=0)
        if gap.max() > r_tool + DISTANCE_TOLERANCE:
            raise PathError(tr("The finishing pass would cut up to {depth} mm deep into the wall where the roughing "
                               "with the Finishing Allowance doesn't fit. Reduce the Finishing Allowance or use a "
                               "smaller tool.").format(depth=f"{gap.max():.1f}"),
                            key="FINISH_ALLOWANCE")
        root = min(roots, key=lambda loop: ring.distances(np.array([loop.path.start])).min())
        walls.setdefault(root, []).append(Loop(ring.started_at(root.path.start), distance))
    return walls


def leave(root, move):
    # away from the wall if there is a ring that was cut next to it
    child = next((child for child in root.children if child.direct), None)
    if child is not None:
        move(child.path.start)
