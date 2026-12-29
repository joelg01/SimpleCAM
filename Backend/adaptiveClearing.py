import importlib
import importlib.util
import math
import threading
from collections import namedtuple
from functools import lru_cache

import numpy as np

from Backend.i18n import tr
from Backend.profilePath import Path, PathError, Segment, cross, left_normal, unit


# Adaptive roughing of Mill Contour Pocket: instead of rings the tool steers along the material so that its load stays the
# same, with the whole Step Z as depth and a small side step (cutting cross-section / depth). The first ring of the normal
# roughing cuts with its full width, so there the depth has to be small; here nothing does, except where a place is too
# narrow for it, that is cut in shallow layers. Backend/adaptiveKernels.py calculates the moves (Numba).

MAX_SIDE_STEP = 0.7 # of the tool radius
GRID = 1 / 20 # distance of the grid points at most, of the tool radius
COARSE_GRID = 1 / 6 # a large pocket with a small tool gets a coarser grid, up to this
MAX_CELLS = 8_000_000
MAX_POINTS = 1_000_000 # of the tool path (some seconds)
MAX_PARTS = 200_000
STEP = 0.08 # length of the steps, of the tool radius
HELIX = 0.6 # radius of the helix the tool enters on, of the tool radius
LEAST_HELIX = 0.12
WALL_SLACK = 0.005 # the passes stay this much further from the walls than the lap along them
OVERLOAD = 1.25 # a lap along the walls may cut this much more than the side step, else the place gets shallow layers
WINDOW = 0.4 # the load is the mean over this length, of the tool radius
MAX_ATTEMPTS = 12 # to find the places along a wall that are cut before the lap
CORNER_LOAD = 1.1 # load of the arcs in a corner at most, of the side step
LEAST_CORNER = 0.2 # rad, a smaller turn isn't a corner
LEAST_TURN = 0.05 # rad, smaller ones between two segments belong to the wall (contours of a DXF have many)
TIGHT = 2 # an arc of the path with a smaller radius is a corner too, of the tool radius
CORNER_GAP = 0.3 # turns closer together than this are one corner, of the tool radius
MAX_BEND = 1 # rad, a wall is followed from the corner until it has turned this much
MAX_ARCS = 100 # in one corner
LEAST_ARC = 0.02 # radius of the last arc, of the tool radius: what is left then is little enough for the lap,
LEAST_ARC_STEP = 0.1 # but at most this much of the side step
CLOSER = np.array([0.6, 0.35, 0.2, 0.1, 0.05, 0.02]) # points before the end of a segment, of the last step
CORNER_LEAD = 0.5 # straight before and after such an arc, of the tool radius
CORNER_INSET = 0.05 # it starts this far beside the wall, where the passes leave a thin skin, of the tool radius
CORNER_LEADS = (0.5, 1, 1.5, 2, 3, 4) # before it further back, where the tool can go down
SLOT_SLOPE = 0.1 # depth per distance in the shallow layers at most
LIFT = 0.1 # above the floor on the way to the next pass
CLEARANCE_Z = 0.5 # above the material that is left at this depth

# the parts of the roughing at one depth. start, direct: the first point and whether the tool can go straight to it through
# what is already cleared. rows: lines and arcs, end x, y, center x, y, radius (0: line, negative: clockwise)
Helix = namedtuple("Helix", ["center", "radius"])
Pass = namedtuple("Pass", ["start", "direct", "rows"])
Corner = namedtuple("Corner", ["start", "direct", "rows"]) # a Pass around a corner, slower on its small arc
Slot = namedtuple("Slot", ["start", "closed", "rows", "width"]) # in shallow layers, width: of the material in the way
Lap = namedtuple("Lap", ["path", "direct", "ramp"]) # along a wall, ramp: there is no place to go down before it


def available():
    return importlib.util.find_spec("numba") is not None


@lru_cache(maxsize=1)
def prepare():
    # loads the compiled code in the background, the first time ever it takes some seconds to compile
    def load():
        try:
            load_kernels()
        except PathError:
            pass # the calculation of the moves reports it

    threading.Thread(target=load, daemon=True).start()


def load_kernels():
    try:
        return importlib.import_module("Backend.adaptiveKernels")
    except Exception as error: # besides the import anything can go wrong in the compiler
        raise PathError(tr("Adaptive Clearing needs Numba, which doesn't work here: {error}").format(error=error),
                        key="ADAPTIVE")


def useful(tool):
    # not where the tool can cut its full width at the whole Step Z anyway
    r_tool, area, step_z = tool
    return area < 2 * r_tool * step_z


def too_large():
    return PathError(tr("The pocket is too large for Adaptive Clearing with this tool. Use a larger tool or one with a "
                        "larger cutting cross-section, or turn it off."), key="ADAPTIVE")


def side_step(tool):
    # at the whole Step Z
    r_tool, area, step_z = tool
    return min(area / step_z, MAX_SIDE_STEP * r_tool)


def check(region, tool, distance):
    # raises the errors that are known without calculating the moves
    if not available():
        raise PathError(tr("Adaptive Clearing needs the Python package numba."), key="ADAPTIVE")
    prepare()
    length = region.removed(distance).area() / side_step(tool)
    if length / (STEP * tool[0]) > MAX_POINTS:
        raise too_large()


def rough(moves, region, z0, stock_z, tool, distance):
    # adds the roughing to a MoveList, distance: of the tool center from the walls
    r_tool, area, step_z = tool
    passes_z = math.ceil(stock_z / step_z - 1e-9)
    step_z = stock_z / passes_z
    step_xy = min(area / step_z, MAX_SIDE_STEP * r_tool)
    origin = region.contours[0].start
    parts = plan(Shape(region, origin), r_tool, step_xy, distance)
    pitch = area / (2.33 * r_tool) # like the circular pocket
    slope = min(SLOT_SLOPE, area / (math.pi * r_tool ** 2)) # going down the whole face of the tool cuts
    for i in range(passes_z):
        floor = z0 + (passes_z - 1 - i) * step_z
        top = floor + step_z
        for part in parts:
            if isinstance(part, Helix):
                enter(moves, part.center + origin, part.radius, top, floor, pitch)
            elif isinstance(part, (Pass, Corner)):
                link(moves, region, part.start + origin, part.direct, top, floor, distance)
                follow(moves, "ROUGH", part.rows, origin, edge=r_tool if isinstance(part, Corner) else 0)
            elif isinstance(part, Slot):
                cut_slot(moves, region, part, origin, top, floor, area / part.width, slope, distance)
            else:
                path = part.path.transformed(lambda p: p + origin, lambda v: v)
                if part.ramp:
                    moves.ramp(path, top, floor)
                else:
                    link(moves, region, path.start, part.direct, top, floor, distance)
                for segment in path.segments:
                    moves.along("ROUGH", segment)


def enter(moves, center, radius, top, floor, pitch):
    # down on a helix, then one lap at the floor
    start, across = center + (radius, 0), center - (radius, 0)
    top = min(moves.z_save, top + CLEARANCE_Z)
    moves.over(start)
    moves.go("TRAVEL", height=top)
    halves = 2 * math.ceil((top - floor) / pitch)
    for k in range(1, halves + 3):
        height = max(top + (floor - top) * k / halves, floor)
        moves.arc("PLUNGE" if k <= halves else "ROUGH", across if k % 2 else start, center, True, height)


def link(moves, region, point, direct, top, floor, distance):
    # to the start of a pass at the floor, where everything is cleared
    if direct:
        if math.dist(point, (moves.x, moves.y)) > 1e-6:
            moves.go("LINK", height=floor + LIFT)
            moves.go("LINK", point)
    else:
        hop(moves, region, point, top, distance)
    moves.go("LINK", height=floor)


def hop(moves, region, point, top, distance):
    # to a point above the material that is left at this depth, over the top of the walls if one is in between
    height = min(top + CLEARANCE_Z, moves.z_save)
    position = np.array([moves.x, moves.y])
    if moves.moves and region.link_distance(position, point) >= distance - 0.012:
        moves.go("LINK", height=height)
        moves.go("LINK", point)
    else:
        moves.over(point)
        moves.go("TRAVEL", height=height)


def follow(moves, feed, rows, origin, start_z = None, end_z = None, edge = 0):
    # lines and arcs, start_z to end_z: evenly down on the way. edge: the feed is that of the outside of the tool, this
    # far from its center
    lengths = [0.0] * len(rows)
    if start_z is not None:
        ways = np.vstack([np.array([moves.x, moves.y]) - origin, rows[:, :2]])
        lengths = [rows_length(a, row[None]) for a, row in zip(ways, rows)]
    total, done = max(sum(lengths), 1e-9), 0.0
    for row, length in zip(rows, lengths):
        done += length
        height = None if start_z is None else start_z + (end_z - start_z) * done / total
        if row[4]:
            moves.arc(feed, row[:2] + origin, row[2:4] + origin, row[4] > 0, height,
                      abs(row[4]) / (abs(row[4]) + edge))
        else:
            moves.go(feed, row[:2] + origin, height)


def cut_slot(moves, region, slot, origin, top, floor, layer, slope, distance):
    # a narrow place in shallow layers: up and down its way, or around and around if it is closed
    start = slot.start
    hop(moves, region, start + origin, top, distance)
    moves.go("PLUNGE", height=top)
    length = rows_length(start, slot.rows)
    if slot.closed:
        count = math.ceil((top - floor) / min(layer, slope * length) - 1e-9)
        for k in range(count + 1): # the last one at the floor
            follow(moves, "ROUGH", slot.rows, origin, top - (top - floor) * min(k / count, 1),
                   top - (top - floor) * min((k + 1) / count, 1))
        return
    count = math.ceil((top - floor) / layer - 1e-9)
    lead = (top - floor) / count / slope # of the way down to the next layer
    if lead > length / 2:
        # short: down all along, so between two passes at the ends lie two of them
        count = math.ceil((top - floor) / min(layer / 2, slope * length) - 1e-9)
    ways = [(start, slot.rows), (slot.rows[-1, :2], reversed_rows(start, slot.rows))]
    height = top
    for k in range(count):
        start, rows = ways[k % 2]
        below = top - (top - floor) * (k + 1) / count
        if lead <= length / 2:
            down = first_rows(start, rows, lead)
            follow(moves, "ROUGH", down, origin, height, below)
            follow(moves, "ROUGH", reversed_rows(start, down), origin)
            follow(moves, "ROUGH", rows, origin)
        else:
            follow(moves, "ROUGH", rows, origin, height, below)
        height = below
    if lead > length / 2:
        follow(moves, "ROUGH", ways[count % 2][1], origin)


def first_rows(start, rows, length):
    # the first part of the way with this length
    result = []
    for row in rows:
        part = rows_length(start, row[None])
        if part >= length:
            row = row.copy()
            if row[4]:
                angle = length / row[4]
                c, s = math.cos(angle), math.sin(angle)
                x, y = start - row[2:4]
                row[:2] = row[2] + c * x - s * y, row[3] + s * x + c * y
            else:
                row[:2] = start + (row[:2] - start) * length / part
            result.append(row)
            break
        result.append(row)
        length -= part
        start = row[:2]
    return np.array(result)


def rows_length(start, rows):
    points = np.vstack([start, rows[:, :2]])
    chords = np.linalg.norm(np.diff(points, axis=0), axis=1)
    radius = np.abs(rows[:, 4])
    arcs = radius > 0
    a, b = points[:-1][arcs] - rows[arcs, 2:4], points[1:][arcs] - rows[arcs, 2:4]
    angles = np.arctan2(b[:, 1], b[:, 0]) - np.arctan2(a[:, 1], a[:, 0])
    chords[arcs] = radius[arcs] * np.mod(np.where(rows[arcs, 4] > 0, angles, -angles), 2 * np.pi)
    return float(chords.sum())


def reversed_rows(start, rows):
    points = np.vstack([start, rows[:, :2]])
    back = rows[::-1].copy()
    back[:, :2] = points[:-1][::-1]
    back[:, 4] *= -1
    return back


class Shape:
    """A Region seen from its origin. The same shape somewhere else is equal, so the copies of a pattern share a plan."""
    def __init__(self, region, origin):
        self.region = region
        self.origin = origin
        rows = []
        for contour in region.contours:
            for segment in contour.segments:
                arc = segment.is_arc()
                center = segment.center - origin if arc else (0, 0)
                rows.append([*(segment.start - origin), *(segment.end - origin), *center, segment.radius() if arc else 0,
                             1 if segment.ccw else -1, segment.sweep() if arc else 0])
        self.segments = np.array(rows, dtype=float)
        self.key = (np.round(self.segments, 4) + 0.0).tobytes()

    def __eq__(self, other):
        return self.key == other.key

    def __hash__(self):
        return hash(self.key)


@lru_cache(maxsize=8)
def plan(shape, r_tool, step_xy, distance):
    # the parts of one depth in their order, seen from the origin of the shape
    kernels = load_kernels()
    region, origin = shape.region, shape.origin
    polygons = [np.ascontiguousarray(polygon - origin) for polygon in region.polygons]
    size = np.ptp(polygons[0], axis=0) + 2 * r_tool
    h = min(GRID * r_tool, math.sqrt(0.4 * r_tool * step_xy))
    h = max(h, math.sqrt(size[0] * size[1] / MAX_CELLS))
    if h > COARSE_GRID * r_tool:
        raise too_large()
    x0, y0 = (float(value) for value in polygons[0].min(axis=0) - 3 * h)
    nx, ny = (int(math.ceil(value / h)) + 1 for value in np.ptp(polygons[0], axis=0) + 6 * h)

    walls = np.full((ny, nx), 1e6, dtype=np.float32)
    kernels.wall_distances(walls, x0, y0, h, distance + (HELIX + 0.1) * r_tool, shape.segments)
    kernels.spread(walls, h)
    inside = np.zeros((ny, nx), dtype=bool)
    for index, polygon in enumerate(polygons):
        kernels.fill(inside, x0, y0, h, polygon, index == 0)
    np.negative(walls, out=walls, where=~inside)
    walls -= np.float32(distance + WALL_SLACK + 0.2 * h * h / r_tool)
    way = np.full((ny, nx), r_tool + 3 * h, dtype=np.float32) # nothing is cleared yet
    grid = (x0, y0, h, r_tool)

    points = np.empty((MAX_POINTS + 1000, 2))
    found = np.empty((MAX_PARTS, 4))
    target = math.acos(1 - step_xy / r_tool)
    status, _, count = kernels.clear(way, walls, *grid, target, min(0.1 * r_tool, step_xy / 2), STEP * r_tool,
                                     HELIX * r_tool, LEAST_HELIX * r_tool, 0.1 * r_tool * step_xy, points, found)
    if status != kernels.OK:
        raise too_large()
    parts = []
    tolerance = min(0.01, 0.05 * step_xy)
    position = None
    for kind, first, end, direct in found[:count].astype(int).tolist():
        if kind == kernels.HELIX:
            center = (points[first] + points[first + 32]) / 2
            parts.append(Helix(center, math.dist(center, points[first])))
        else:
            parts.append(Pass(points[first].copy(), bool(direct), simplified(kernels, points[first:end], tolerance)))
        position = points[end - 1].copy()

    def fits(path):
        return region.distances(np.vstack([segment.samples(STEP * r_tool) for segment in path.segments]) + origin).min() \
            >= distance - WALL_SLACK

    loops = [path.transformed(lambda p: p - origin, lambda v: v) for path in region.offsets(distance)]
    while loops:
        path = loops[0] if position is None else min(loops, key=lambda path: path.distances(position[None])[0])
        loops.remove(path)
        new, position = wall_lap(kernels, way, walls, grid, path, step_xy, position, fits)
        parts += new
    return parts


def simplified(kernels, points, tolerance):
    rows = np.empty((len(points), 5))
    return rows[:kernels.simplify(points, 0, len(points), tolerance, rows)].copy()


def wall_lap(kernels, way, walls, grid, path, step_xy, position, fits):
    # (parts, the position after them) for the lap along a wall: first the places where it would cut too much. What it
    # cuts depends on where it starts and on the places cut before it, so it is tried again after every change.
    # fits(path): whether it keeps the distance to all walls
    r_tool = grid[-1]
    tolerance = 0.003
    standing = position # where the tool is, None if unknown
    parts = []
    tried = [] # corners that got arcs
    path, clear = started_where_clear(kernels, way, walls, grid, path, position)
    moved = False
    for attempt in range(MAX_ATTEMPTS + 1):
        points, along, removed = lap_points(path, STEP / 2 * r_tool) # in corners larger steps give a too high load
        after = way.copy()
        kernels.follow(after, *grid, points, removed)
        mean = mean_around(along, removed, WINDOW * r_tool)
        high = mean > OVERLOAD * step_xy
        if not high.any() or attempt == MAX_ATTEMPTS:
            break
        # a little further on both sides
        half = along[-1] / 2
        gaps = [np.min(np.abs((along[high] - place + half) % along[-1] - half)) for place in along]
        slots = np.array(gaps) <= WINDOW * r_tool
        width = lambda mean: min(1.1 * float(mean.max()), 2 * r_tool)
        if slots.mean() > 0.9:
            way[:] = after
            return parts + [Slot(points[0].copy(), True, simplified(kernels, points, tolerance), width(mean))], points[-1]
        if (slots[0] or slots[-1]) and not moved:
            # from a point that isn't in such a place, so none goes on beyond the end
            path = path.started_at(points[int(np.argmin(slots))])
            moved = True
            continue
        edges = np.flatnonzero(np.diff(np.concatenate(([0], slots.astype(int), [0]))))
        for a, b in zip(edges[::2], edges[1::2]):
            a, b = max(a - 1, 0), min(b + 1, len(points))
            place = points[a:b].copy()
            corner = corner_in(path, place, r_tool, tried)
            if corner is not None:
                tried.append(corner.point)
                arcs = corner_arcs(kernels, way, walls, grid, corner, step_xy, standing, fits)
                if arcs is not None:
                    parts += arcs
                    position = standing = arcs[-1].rows[-1, :2]
                    continue
            parts.append(Slot(place[0], False, simplified(kernels, place, tolerance), width(mean[a:b])))
            kernels.follow(way, *grid, place, np.empty(b - a))
            position = place[-1]
            standing = None # a slot can end at both of its ends
        path, clear = started_where_clear(kernels, way, walls, grid, path, position)
        moved = False
    direct = clear and standing is not None and bool(kernels.is_free(way, walls, *grid, *standing, *path.start))
    parts.append(Lap(path, direct, not is_clear(kernels, way, walls, grid, path.start)))
    way[:] = after
    return parts, path.start


def turn_between(before, after):
    # rad, positive: to the left, so an inside corner
    u, v = before.tangent_end(), after.tangent_start()
    return math.atan2(cross(u, v), u @ v)


def part_of(segment, start, end):
    # between two distances along it
    def at(length):
        if not segment.is_arc():
            return segment.start + unit(segment.end - segment.start) * length
        angle = segment.angle(segment.start) + (length if segment.ccw else -length) / segment.radius()
        return segment.center + segment.radius() * np.array([math.cos(angle), math.sin(angle)])

    return Segment(at(start), at(end), segment.center, segment.ccw)


def corner_in(path, place, r_tool, tried):
    # the inside corner of a closed path at the place (points of the path) that turns the most and isn't in tried, None if
    # there is none. A corner is a turn between two segments, a tight arc or several of them close together
    segments = path.segments
    count = len(segments)
    joints = [turn_between(segments[k - 1], segments[k]) for k in range(count)] # before the segment
    lengths = [segment.length() for segment in segments]
    tight = [segment.is_arc() and segment.ccw and segment.radius() < TIGHT * r_tool for segment in segments]
    best = None
    for k in range(count):
        for first, last in ([(k, k)] if joints[k] > LEAST_TURN else []) + ([(k, k + 1)] if tight[k] else []):
            # segments first to last - 1 (none for a turn between two) are the corner
            points = segments[k].samples(STEP * r_tool) if last > first else segments[k].start[None]
            if np.linalg.norm(place[:, None] - points[None], axis=2).min() > STEP:
                continue
            for step in (-1, 1):
                gap, index = 0.0, first - 1 if step < 0 else last
                while last - first < count - 2 and gap < CORNER_GAP * r_tool:
                    if tight[index % count]:
                        gap = 0.0
                    else:
                        gap += lengths[index % count]
                    joint = joints[(index if step < 0 else index + 1) % count]
                    if gap < CORNER_GAP * r_tool and (gap == 0 or joint > LEAST_TURN):
                        first, last, gap = min(first, index), max(last, index + 1), 0.0
                    index += step
            turn = sum(joints[index % count] for index in range(first, last + 1)) + sum(
                segments[index % count].sweep() * (1 if segments[index % count].ccw else -1)
                for index in range(first, last) if segments[index % count].is_arc())
            if not LEAST_CORNER <= turn < math.pi - LEAST_CORNER or (best is not None and turn <= best[0]):
                continue
            inner = [segments[index % count] for index in range(first, last)]
            point = inner[len(inner) // 2].start if inner else segments[first % count].start
            if all(math.dist(point, other) > 1e-3 for other in tried):
                best = turn, first, last, inner, point
    if best is None:
        return None
    turn, first, last, inner, point = best
    reach = (2 * r_tool * math.tan(turn / 2) + 2 * CORNER_LEADS[-1] * r_tool)

    def wall(index, step):
        # the segments from the corner on, up to the next corner or bend
        result, bend, length = [], 0.0, 0.0
        for _ in range(count - (last - first)):
            segment = segments[index % count]
            if segment.is_arc():
                left = (MAX_BEND - bend) * segment.radius()
                bend += segment.sweep()
                if bend > MAX_BEND:
                    whole = segment.length()
                    result.append(part_of(segment, 0, left) if step > 0 else part_of(segment, whole - left, whole))
                    break
            result.append(segment)
            length += lengths[index % count]
            joint = abs(joints[(index + 1 if step > 0 else index) % count])
            bend += joint
            if joint > LEAST_TURN or bend > MAX_BEND or length > reach:
                break
            index += step
        return result

    return WallCorner(point, wall(first - 1, -1), inner, wall(last, 1))


class WallCorner:
    """An inside corner of the path along a wall, between two walls of lines and arcs (each from the corner on)"""
    def __init__(self, point, before, inner, after):
        self.point = point
        self.walls = (before, after)
        self.inner = inner
        self.inner_points = np.vstack([segment.samples(0.02) for segment in inner]) if inner else None
        self.lengths = [[segment.length() for segment in wall] for wall in self.walls]
        self.found = {}

    def foot(self, side, center):
        # (the closest point of a wall, direction of travel there, its distance from the corner along the wall)
        best = None
        along = 0.0
        for segment, length in zip(self.walls[side], self.lengths[side]):
            point = segment.nearest(center)[0]
            distance = math.dist(point, center)
            if best is None or distance < best[0] - 1e-9:
                best = distance, point, segment, along
            along += length
        _, point, segment, along = best
        way = min(max(segment.position(point), 0), segment.length())
        return point, segment.tangent(point), along + (way if side else segment.length() - way)

    def arc(self, radius):
        # the arc that touches both walls: (center, foot on the wall before, on that after it), None if there is none
        if radius not in self.found:
            self.found[radius] = self.find_arc(radius)
        return self.found[radius]

    def find_arc(self, radius):
        before, after = self.walls[0][0], self.walls[1][0]
        feet = (before.end, before.tangent_end()), (after.start, after.tangent_start())
        for _ in range(20):
            # touches the tangents there
            (a, u), (b, v) = (foot[:2] for foot in feet)
            normals = np.array([left_normal(u), left_normal(v)])
            if abs(cross(u, v)) < 1e-3:
                return None
            center = np.linalg.solve(normals, [normals[0] @ a + radius, normals[1] @ b + radius])
            feet = self.foot(0, center), self.foot(1, center)
            if all(abs((center - point) @ left_normal(way) - radius) < 1e-4 and abs((center - point) @ way) < 1e-3
                   for point, way, _ in feet):
                break
        else:
            return None
        if self.inner and np.linalg.norm(self.inner_points - center, axis=1).min() < radius - 1e-3:
            return None # the corner itself is rounder
        return center, *feet

    def beside(self, side, foot, length):
        # a point this far straight on from a foot, away from the corner, but not in the wall, and the normal there
        point = foot[0] + foot[1] * (length if side else -length)
        wall, way, _ = self.foot(side, point)
        normal = left_normal(way)
        return point - min((point - wall) @ normal, 0) * normal, normal

    def path(self, radius, lead_in, lead, inset):
        # from one wall to the other
        center, a, b = self.arc(radius)
        start, normal = self.beside(0, a, lead_in)
        a, b, end = a[0], b[0], self.beside(1, b, lead)[0]
        # exactly on one circle
        b = center + unit(b - center) * math.dist(a, center)
        return Path([Segment(start + normal * inset, a), Segment(a, b, center, True), Segment(b, end)])

    def lap(self, lead):
        # the way along the walls through the corner
        result = list(self.inner)
        for side, wall in enumerate(self.walls):
            left = lead
            for segment, length in zip(wall, self.lengths[side]):
                if length > left:
                    segment = part_of(segment, 0, left) if side else part_of(segment, length - left, length)
                result.insert(len(result) if side else 0, segment)
                left -= length
                if left <= 0:
                    break
        return Path(result)


def corner_arcs(kernels, way, walls, grid, corner, step_xy, position, fits):
    """
    The passes that clear a corner at the full depth: arcs that touch both walls like in Mill_Polygon_Pocket, each with
    the smallest radius that doesn't cut too much, until the lap along the wall can go through. Clears them in way too,
    None if that doesn't work here.
    """
    x0, y0, h, r_tool = grid
    lead, inset = CORNER_LEAD * r_tool, CORNER_INSET * r_tool
    room = [sum(lengths) for lengths in corner.lengths]

    def possible(radius):
        arc = corner.arc(radius)
        return arc is not None and all(foot[2] <= length - lead for foot, length in zip(arc[1:], room))

    # the largest and the smallest arc that touch both walls
    radius = next((radius for radius in 2 * r_tool * 0.85 ** np.arange(28) if possible(radius)
                   and fits(corner.path(radius, lead, lead, inset))), None)
    if radius is None:
        return None
    least = min(LEAST_ARC * r_tool, LEAST_ARC_STEP * step_xy)
    if radius <= least:
        return None
    if not possible(least):
        low, high = least, radius
        while high - low > 1e-3 * r_tool:
            middle = (low + high) / 2
            low, high = (low, middle) if possible(middle) else (middle, high)
        least = high
    # only the grid around the corner
    _, a, b = corner.arc(radius)
    reach = max(math.dist(corner.point, foot[0]) for foot in (a, b)) + CORNER_LEADS[-1] * r_tool + 1.5 * r_tool
    i0, j0 = (max(int((c - o - reach) / h), 0) for c, o in zip(corner.point, (x0, y0)))
    size = int(2 * reach / h) + 3
    near = way[j0:j0 + size, i0:i0 + size]
    left, limits = near.copy(), walls[j0:j0 + size, i0:i0 + size].copy()
    around = (x0 + i0 * h, y0 + j0 * h, h, r_tool)

    def load(radius, material):
        # the largest mean over the window, of the side step. Clears it in material. radius None: of the lap
        path = corner.lap(lead) if radius is None else corner.path(radius, lead, lead, inset)
        points, along, removed = lap_points(path, STEP / 2 * r_tool)
        kernels.follow(material, *around, points, removed)
        lengths = np.diff(along, prepend=0)
        total = np.cumsum(removed * lengths)
        if radius is not None:
            # on the arc the outside of the tool cuts along a much longer way than its center, there the feed is lower
            first, last = (path.segments[0].length(), along[-1] - path.segments[-1].length())
            lengths[(along > first + 1e-9) & (along < last + 1e-9)] *= (radius + r_tool) / radius
            along = np.cumsum(lengths)
        window = WINDOW * r_tool
        return (np.interp(along + window, along, total) - total).max() / window / step_xy

    parts = []
    if load(radius, left.copy()) > CORNER_LOAD:
        return None
    while radius > 1.01 * least and load(None, left.copy()) > OVERLOAD:
        low, high = least, radius
        for k in range(9):
            middle = (low + high) / 2
            if k == 0:
                middle = least # maybe the last one is enough
            if not possible(middle) or load(middle, left.copy()) > CORNER_LOAD:
                low = middle
            else:
                high = middle
            if high == low:
                break
        if len(parts) == MAX_ARCS or (parts and high > radius - 1e-3 * r_tool):
            return None
        radius = high
        back = room[0] - corner.arc(radius)[1][2]
        paths = (corner.path(radius, factor * r_tool, lead, inset) for factor in CORNER_LEADS if factor * r_tool <= back)
        path = next((path for path in paths if is_clear(kernels, left, limits, around, path.start) and fits(path)), None)
        if path is None:
            return None
        direct = position is not None and bool(kernels.is_free(way if not parts else left, walls if not parts else limits,
                                                               *(grid if not parts else around), *position, *path.start))
        parts.append(Corner(path.start, direct, path_rows(path)))
        load(radius, left)
        position = path.end
    near[:] = left
    return parts or None


def path_rows(path):
    return np.array([[*segment.end, *(segment.center if segment.is_arc() else (0, 0)),
                      (segment.radius() if segment.ccw else -segment.radius()) if segment.is_arc() else 0]
                     for segment in path.segments])


def lap_points(path, step):
    # (points of the path, the distance to each along it, an array for what is removed there). Closer together at the end
    # of a segment, where a corner can follow: the last tenths of a millimetre into it cut the most
    parts = []
    for segment in path.segments:
        part = segment.samples(step)
        before, end = part[-2], part[-1] # so close together that on an arc they can lie on a line
        part = np.vstack([part[:-1], end + (before - end) * CLOSER[:, None], end])
        parts.append(part)
    points = np.vstack(parts)
    lengths = np.append(0, np.linalg.norm(np.diff(points, axis=0), axis=1))
    keep = lengths > 1e-9
    keep[0] = True
    return np.ascontiguousarray(points[keep]), np.cumsum(lengths[keep]), np.zeros(np.count_nonzero(keep))


def mean_around(along, values, window):
    # mean of the values (per mm) over the window around each point of a closed path
    total = np.cumsum(values * np.diff(along, prepend=0))

    def up_to(place):
        return np.interp(np.mod(place, along[-1]), along, total) + np.floor(place / along[-1]) * total[-1]

    return (up_to(along + window / 2) - up_to(along - window / 2)) / window


def is_clear(kernels, way, walls, grid, point):
    # whether the tool can go down there
    return bool(kernels.is_free(way, walls, *grid, *point, *point))


def started_where_clear(kernels, way, walls, grid, path, position):
    # (the closed path from its point closest to position where the tool can go down, whether there is one)
    points = lap_points(path, STEP * grid[-1])[0]
    order = range(len(points)) if position is None else np.argsort(np.linalg.norm(points - position, axis=1), kind="stable")
    for index in order:
        if is_clear(kernels, way, walls, grid, points[index]):
            path = path.started_at(points[index])
            return path, is_clear(kernels, way, walls, grid, path.start)
    return path, False
