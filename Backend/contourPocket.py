import math
from collections import namedtuple
from functools import lru_cache

import numpy as np
from manifold3d import CrossSection, FillRule

from Backend import adaptiveClearing
from Backend.closedProfile import DISTANCE_TOLERANCE, MAX_RAMP_LAPS, MAX_RINGS, RAMP_SLOPE, halved
from Backend.i18n import tr
from Backend.profilePath import (EPS, OFFSET_TOLERANCE, Path, PathError, chain_loops, left_normal, middle, norm,
                                 polygon_path, split_at_crossings)


# Toolpath of Mill Contour Pocket: everything inside a closed contour is removed, except the islands in it. The material
# is cut in rings that keep the same distance from all walls (the outline and the islands together), from the middle to
# the walls. The tool enters on a ramp along a ring.

CLEARANCE_Z = 1 # the ramp starts this far above the material
SAMPLE = 1.0 # distance of the points that find out which rings lie next to each other
MAX_LINK = 50 # the tool stays down for a straight way of up to this length (mm) to the next ring, else it goes over the top
LINK_TOLERANCE = 0.012 # a straight way may come this much closer to a wall (the walls are polygons there)
WALL_SAMPLE = 0.5 # distance of the points on a wall that are compared with the roughing
LEAVE_XY = 0.5 # distance from the wall where the tool goes down and up for the finishing
CIRCLE_SEGMENTS = 180 # of the arcs in polygons

# a move of the pocket: end x, y, z, feed is TRAVEL, ROUGH, PLUNGE, FINISH or LINK (through what is already cleared), center
# None for a line
# slower: factor of the feed
PocketMove = namedtuple("PocketMove", ["feed", "x", "y", "z", "center", "ccw", "slower"], defaults=[1.0])


class Region:
    """The area of a pocket: inside the closed path outer and outside the closed paths islands, which may overlap."""
    def __init__(self, outer, islands = ()):
        # the pocket lies on the left of every contour. An island that is there twice counts once
        islands = {island.text(): island for island in islands}.values()
        self.contours = [outer if outer.signed_area() > 0 else outer.reversed()]
        self.contours += [island.reversed() if island.signed_area() > 0 else island for island in islands]
        self.polygons = [contour.points() for contour in self.contours]
        self.section = CrossSection([self.polygons[0]], fillrule=FillRule.EvenOdd)
        for polygon in self.polygons[1:]:
            self.section -= CrossSection([polygon], fillrule=FillRule.EvenOdd)
        self.edge_starts = np.vstack([polygon[:-1] for polygon in self.polygons])
        self.edge_ends = np.vstack([polygon[1:] for polygon in self.polygons])

    def distances(self, points):
        # distance of each point to the closest wall
        return np.min([contour.distances(points) for contour in self.contours], axis=0)

    def contains(self, points):
        inside = in_polygon(points, self.polygons[0])
        for polygon in self.polygons[1:]:
            inside &= ~in_polygon(points, polygon)
        return inside

    def offset_section(self, distance):
        return self.section.offset(-distance, circular_segments=CIRCLE_SEGMENTS).simplify(0.002)

    def offsets(self, distance):
        # the closed paths that keep the distance to all walls, possibly none, the pocket on their left
        section = self.offset_section(distance)
        if section.is_empty():
            return []
        paths = self.exact_offsets(distance)
        if paths is not None:
            # touching contours can end in a chain that isn't the area: then the polygons are used, they always work
            difference = abs(sum(path.signed_area() for path in paths) - section.area())
            length = sum(segment.length() for path in paths for segment in path.segments)
            if difference <= 0.02 * length + 0.01:
                return paths
        return [path for path in map(polygon_path, section.to_polygons()) if path is not None]

    def exact_offsets(self, distance):
        # the offset paths with the arcs of the contours, None if they can't be calculated
        simple = []
        try:
            for contour in self.contours:
                simple.append(contour.simple_offset(distance))
        except PathError:
            simple = []
        if simple and self.contains(np.array([path.start for path in simple])).all() \
                and all(self.clear_of(path, distance) for path in simple):
            return simple
        try:
            raw, skip = [], []
            for contour in self.contours:
                part = contour.raw_offset(distance)
                skip += contour.too_close(part, distance)
                raw += part
            pieces = split_at_crossings(raw, skip)
            if not pieces:
                return []
            middles = np.array([middle(piece) for piece, _ in pieces])
            valid = (self.distances(middles) >= distance - OFFSET_TOLERANCE) & self.contains(middles)
            return [Path(loop) for loop in chain_loops(pieces, valid)]
        except (PathError, ValueError, ZeroDivisionError):
            return None

    def clear_of(self, offset, distance):
        return all(contour.clear_of(offset, distance) for contour in self.contours)

    def link_distance(self, a, b):
        # smallest distance of the straight way from a to b to the walls, 0 if it crosses one
        starts, along = self.edge_starts, self.edge_ends - self.edge_starts
        way = b - a
        length = float(way @ way)
        if length < EPS ** 2:
            return float(point_distances(a, starts, along).min())
        # crossing: the ends of each lie on different sides of the other
        side_a = along[:, 0] * (a[1] - starts[:, 1]) - along[:, 1] * (a[0] - starts[:, 0])
        side_b = along[:, 0] * (b[1] - starts[:, 1]) - along[:, 1] * (b[0] - starts[:, 0])
        side_start = way[0] * (starts[:, 1] - a[1]) - way[1] * (starts[:, 0] - a[0])
        side_end = way[0] * (self.edge_ends[:, 1] - a[1]) - way[1] * (self.edge_ends[:, 0] - a[0])
        if np.any((side_a * side_b < 0) & (side_start * side_end < 0)):
            return 0.0
        part = np.clip((starts - a) @ way / length, 0, 1)
        corners = np.linalg.norm(a + part[:, None] * way - starts, axis=1).min()
        return float(min(corners, point_distances(a, starts, along).min(), point_distances(b, starts, along).min()))

    def removed(self, r_tool):
        # CrossSection of the area a tool of this radius can remove
        return self.offset_section(r_tool).offset(r_tool, circular_segments=CIRCLE_SEGMENTS) ^ self.section

    def left_over(self, r_tool):
        # how many places the tool doesn't get into, without the usual rests in the corners
        rest = self.section - self.removed(r_tool)
        return sum(part.area() > r_tool ** 2 for part in rest.decompose())


def point_distances(point, starts, along):
    # distance of a point to each of the lines from starts to starts + along
    part = np.clip(((point - starts) * along).sum(axis=1) / np.maximum((along ** 2).sum(axis=1), 1e-18), 0, 1)
    return np.linalg.norm(starts + part[:, None] * along - point, axis=1)


def in_polygon(points, polygon):
    x0, y0 = polygon.T
    x1, y1 = np.roll(polygon, -1, axis=0).T
    result = np.zeros(len(points), dtype=bool)
    rise = np.where(y1 == y0, 1.0, y1 - y0)
    for index, (x, y) in enumerate(points):
        crossing = (y0 > y) != (y1 > y)
        result[index] = np.count_nonzero(crossing & (x0 + (y - y0) * (x1 - x0) / rise > x)) % 2
    return result


class Ring:
    """A closed path of the tool center. needs: the rings that are cut before it."""
    def __init__(self, path, level):
        self.path = path
        self.level = level # 0 at the wall, more further away
        self.needs = set()
        points = path.samples(SAMPLE)
        self.points = points[::max(len(points) // 400, 1)]

    def length(self):
        return sum(segment.length() for segment in self.path.segments)


def build_rings(region, distance, step, r_tool):
    # all rings from the wall to the middle, each one needs those next to it that are further away from the walls
    levels = []
    while True:
        rings = [Ring(path, len(levels)) for path in region.offsets(distance + len(levels) * step)]
        if not rings:
            break
        levels.append(rings)
        if len(levels) > MAX_RINGS:
            raise PathError(tr("The pocket needs too many side steps. Use a larger tool or one with a larger cutting "
                               "cross-section."), key="PATH")
    for outer, inner in zip(levels, levels[1:]):
        for ring in inner:
            gaps = [other.path.distances(ring.points).min() for other in outer]
            for other, gap in zip(outer, gaps):
                if gap <= max(step + 0.1, min(gaps)):
                    other.needs.add(ring)
    # a ring in the middle that is too small for a ramp is cut after one it lies in
    for level in range(len(levels) - 1, 0, -1):
        for ring in levels[level]:
            if ring.length() >= np.pi * r_tool or any(ring not in other.needs for other in ring.needs):
                continue
            around = [other for other in levels[level - 1] if ring in other.needs]
            for other in around:
                other.needs.discard(ring)
            ring.needs = {around[0]}
            for later in levels[level - 2] if level > 1 else []:
                if around[0] in later.needs:
                    later.needs.add(ring)
    return levels


def order_rings(region, levels, distance):
    # the rings in the order they are cut: [(Path from its start point, whether the tool stays down on the way to it)].
    # The next one is the closest that has nothing left to wait for, if possible one with a clear way to it
    left = [ring for rings in reversed(levels) for ring in rings]
    done = set()
    order = []
    position = None
    while left:
        ready = [ring for ring in left if ring.needs <= done]
        if not ready:
            ready = left[:1] # can't happen, but nothing may be left out
        direct = None
        if position is not None:
            tries = []
            for ring in ready:
                nearest = ring.path.started_at(position).start
                tries.append((norm(nearest - position), ring, nearest))
            tries.sort(key=lambda entry: (round(entry[0], 2), -entry[1].level))
            direct = next(((ring, point) for gap, ring, point in tries if gap <= MAX_LINK and
                           region.link_distance(position, point) >= distance - LINK_TOLERANCE), None)
            if direct is None:
                direct = way_around(region, ready, position, distance)
        if direct is not None:
            ring, point = direct
            path = ring.path.started_at(point)
        else:
            ring = ready[0] if position is None else tries[0][1]
            path = ring.path
        order.append((halved(path), direct is not None))
        position = path.start
        done.add(ring)
        left.remove(ring)
    return order


def way_around(region, rings, position, distance):
    # (ring, point of it) with a clear straight way where the closest point has a wall in between, None if there is none
    for ring in rings:
        points = ring.points[::max(len(ring.points) // 40, 1)]
        gaps = np.linalg.norm(points - position, axis=1)
        for index in np.argsort(gaps):
            if gaps[index] > MAX_LINK:
                break
            if region.link_distance(position, points[index]) >= distance - LINK_TOLERANCE:
                return ring, points[index]
    return None


def finishing_start(region, wall, rough, position, distance, allowance):
    """
    Where the finishing of a wall ring begins: (point beside it, point on it). The point beside it is where the roughing
    has cut everything. The closest one to position
    """
    points, normals = [], []
    for segment in wall.segments:
        for part in (0.5, 0.25, 0.75): # not at a corner
            point = middle(segment) if part == 0.5 else segment.samples(segment.length() / 4)[int(part * 4)]
            points.append(point)
            normals.append(left_normal(segment.tangent(point)))
    points, normals = np.array(points), np.array(normals)
    order = np.argsort(np.linalg.norm(points - position, axis=1), kind="stable")
    for lead in (allowance + LEAVE_XY, allowance + 1e-3):
        beside = points + normals * lead
        clear = (region.distances(beside) >= distance + lead - 0.01) & region.contains(beside)
        for index in order:
            if clear[index]:
                return beside[index], points[index]
    # a narrow place: from the closest point of the roughing
    nearest = [(ring.path.started_at(point).start, point) for point in points[order[:20]] for ring in rough]
    return min(nearest, key=lambda pair: norm(pair[0] - pair[1]))


class MoveList:
    """The PocketMoves of a pocket and where the tool is after them."""
    def __init__(self, z_save):
        self.moves = []
        self.x = self.y = None
        self.z = z_save
        self.z_save = z_save

    def go(self, feed, point = None, height = None):
        if point is not None:
            self.x, self.y = float(point[0]), float(point[1])
        if height is not None:
            self.z = float(height)
        self.moves.append(PocketMove(feed, self.x, self.y, self.z, None, True))

    def arc(self, feed, point, center, ccw, height = None, slower = 1.0):
        self.go(feed, point, height)
        self.moves[-1] = self.moves[-1]._replace(center=(float(center[0]), float(center[1])), ccw=ccw,
                                                  slower=float(slower))

    def along(self, feed, segment, height = None):
        if segment.is_arc():
            self.arc(feed, segment.end, segment.center, segment.ccw, height)
        else:
            self.go(feed, segment.end, height)

    def over(self, point):
        # over the top to a point
        if self.moves:
            self.go("TRAVEL", height=self.z_save)
        self.go("TRAVEL", point)

    def ramp(self, path, top, floor):
        # down along a ring, from just above the material that is left at this depth
        top = min(self.z_save, top + CLEARANCE_Z)
        self.over(path.start)
        self.go("TRAVEL", height=top)
        length = sum(segment.length() for segment in path.segments)
        laps = min(max(math.ceil((top - floor) / RAMP_SLOPE / length), 1), MAX_RAMP_LAPS)
        cut = 0.0
        for _ in range(laps):
            for segment in path.segments:
                cut += segment.length()
                self.along("PLUNGE", segment, top + (floor - top) * cut / (laps * length))


def wall_paths(region, r_tool, allowance):
    # (paths of the tool along the finished walls, the Rings of the roughing next to them), checks that the tool fits
    walls = region.offsets(r_tool)
    if not walls:
        raise PathError(tr("The tool (diameter {diameter}) doesn't fit anywhere into the pocket.").format(
            diameter=f"{2 * r_tool:g}"), key="PATH")
    rough = [Ring(path, 0) for path in region.offsets(r_tool + allowance)]
    check_finishing(walls, rough, r_tool)
    return walls, rough


def rough_rings(moves, region, z0, stock_z, tool, distance):
    # the roughing in rings that keep the same distance from all walls
    r_tool, area, step_z = tool
    # the first ring cuts with the whole width of the tool, like Mill_Slot
    passes_z = math.ceil(stock_z / min(step_z, area / (2 * r_tool)) - 1e-9)
    step_z = stock_z / passes_z
    step_xy = min(area / step_z, r_tool) # at most the radius: rings further apart leave material in the corners
    order = order_rings(region, build_rings(region, distance, step_xy, r_tool), distance)
    for i in range(passes_z):
        floor = z0 + (passes_z - 1 - i) * step_z
        for path, direct in order:
            if direct:
                moves.go("ROUGH", path.start)
            else:
                moves.ramp(path, floor + step_z, floor)
            for segment in path.segments:
                moves.along("ROUGH", segment)


def pocket_moves(region, z0, stock_z, tool, z_save, allowance, finish_passes, adaptive = False):
    """
    The PocketMoves for a region with the floor z0. tool: (radius, cutting cross-section, step Z). The roughing (rings, or
    Backend/adaptiveClearing.py) stops the allowance from the walls, then every wall gets finish_passes laps at its final
    size.
    """
    r_tool = tool[0]
    walls, rough = wall_paths(region, r_tool, allowance)
    distance = r_tool + allowance # of the roughing
    moves = MoveList(z_save)
    go = moves.go
    if adaptive and adaptiveClearing.useful(tool):
        adaptiveClearing.rough(moves, region, z0, stock_z, tool, distance)
    else:
        rough_rings(moves, region, z0, stock_z, tool, distance)

    left = list(walls)
    while left:
        position = np.array([moves.x, moves.y])
        wall = min(left, key=lambda path: path.distances(position[None])[0])
        left.remove(wall)
        beside, start = finishing_start(region, wall, rough, position, distance - allowance, allowance)
        if region.link_distance(position, beside) >= distance - LINK_TOLERANCE:
            go("ROUGH", beside)
        else:
            moves.over(beside)
            go("TRAVEL", height=z0 + CLEARANCE_Z)
            go("PLUNGE", height=z0)
        go("FINISH", start)
        lap = halved(wall.started_at(start))
        for _ in range(finish_passes):
            for segment in lap.segments:
                moves.along("FINISH", segment)
        go("FINISH", beside)
    go("TRAVEL", height=z_save)
    return moves.moves


def check_finishing(walls, rough, r_tool):
    # an error where the finishing would cut with its full width, because the roughing with the allowance didn't fit
    for wall in walls:
        points = wall.samples(WALL_SAMPLE)
        gap = np.min([ring.path.distances(points) for ring in rough], axis=0).max() if rough else math.inf
        if gap > r_tool + DISTANCE_TOLERANCE:
            raise PathError(tr("A gap in the pocket is only just wide enough for the tool, the roughing with the "
                               "Finishing Allowance doesn't fit into it. Reduce the Finishing Allowance or use a "
                               "smaller tool."), key="FINISH_ALLOWANCE")


def parse_islands(text):
    # the closed paths of the Islands text, each one begins with a G0 line (the first one can begin with G1)
    chunks = [] # (line index, lines)
    for index, line in enumerate(text.splitlines()):
        words = line.split(";", 1)[0].upper().split()
        if words and (words[0] in ("G0", "G00") or not chunks):
            chunks.append((index, []))
        if chunks:
            chunks[-1][1].append(line)
    islands = []
    for number, (first, lines) in enumerate(chunks, 1):
        try:
            path = Path.parse("\n" * first + "\n".join(lines)) # the line numbers of errors are those of the whole text
        except PathError as error:
            raise PathError(tr("Island {number}: {error}").format(number=number, error=error.text), error.line, "ISLANDS")
        if not path.closed():
            raise PathError(tr("Island {number} isn't closed: it has to end at its start.").format(number=number),
                            first + 1, "ISLANDS")
        islands.append(path)
    return islands


def islands_text(paths):
    return "\n".join("G0" + path.text()[2:] for path in paths)


# the views, the error checks and the job ask for the same pocket many times
@lru_cache(maxsize=64)
def region_of(outer_text, islands):
    try:
        outer = Path.parse(outer_text)
    except PathError as error:
        raise PathError(error.text, error.line, "PATH")
    if not outer.closed():
        raise PathError(tr("The path of the pocket isn't closed: it has to end at its start."), key="PATH")
    return Region(outer, parse_islands(islands))


@lru_cache(maxsize=64)
def calculated(outer_text, islands, *values):
    # (moves, None) or (None, the PathError)
    try:
        return pocket_moves(region_of(outer_text, islands), *values), None
    except PathError as error:
        return None, error


@lru_cache(maxsize=64)
def check(outer_text, islands, tool, allowance):
    # the PathError of a pocket with adaptive clearing, None if there is none: quick, without calculating the moves
    try:
        region = region_of(outer_text, islands)
        wall_paths(region, tool[0], allowance)
        if adaptiveClearing.useful(tool):
            adaptiveClearing.check(region, tool, tool[0] + allowance)
    except PathError as error:
        return error
    return None


@lru_cache(maxsize=64)
def removed_polygons(outer_text, islands, r_tool):
    return region_of(outer_text, islands).removed(r_tool).to_polygons()
