from itertools import product

import numpy as np
from manifold3d import CrossSection, FillRule, JoinType

from Backend.contourPocket import islands_text
from Backend.cycleMoves import SAFE_DISTANCE_XY
from Backend.Cycles.cycleMillContourPocket import CycleMillContourPocket
from Backend.Cycles.cycleMillFace import CycleMillFace
from Backend.i18n import tr
from Backend.profilePath import Path, PathError, Segment, cross, in_line, left_normal, line_circle, unit


# Makes the cycle that mills a chosen surface flat ("Face" above the views). Face Surface covers a rectangle and reaches
# past its edges, so it is only used where nothing is in its way. Else it is a Contour Pocket that goes over the open
# sides of the surface and stops at its walls. For a STEP part the result is checked with the solid of the part.

PAST_EDGE = 0.1 # mm the middle of the tool goes past an open side
ABOVE = 0.02 # mm: what of the part is higher than this over the surface is in the way
TOUCH = 0.05 # mm a cut may overlap the part, its solid is made of triangles
WHOLE_STOCK = 0.5 # a surface of at least this part of the stock is milled over the whole stock
LEFT_OVER = 0.05 # mm2 more of the surface that has to be reached for going further past the open sides
DEFAULT_DEPTH = 1.0 # Stock in Z where nothing is known to be above the surface


def face_cycle(contour, islands, top, tool_radius, solid = None, stock = None, stock_top = None):
    """
    The cycle for a surface, its outline is the Contour. solid: triangles (n, 3, 3) of the part in program coordinates, None
    for a flat drawing. stock: (low, high) in XY of the raw material, stock_top: its top, None: the top of the part.
    Raises PathError if the surface can't be milled without cutting into the part.
    """
    if contour.height is None:
        return rectangle_cycle(*rectangle(outline_points(contour.path)), top - DEFAULT_DEPTH, DEFAULT_DEPTH)
    floor = top + contour.height
    depth = max(top, top if stock_top is None else stock_top) - floor
    depth = depth if depth > ABOVE else DEFAULT_DEPTH
    higher = material_above(solid, floor + ABOVE)
    found = free_rectangle(outline_points(contour.path), tool_radius, higher, stock)
    if found is not None:
        return rectangle_cycle(*found, floor, depth)
    path = pocket_path(contour, islands, tool_radius, higher)
    cycle = CycleMillContourPocket()
    cycle.params["PATH"][1] = path.text()
    cycle.params["ISLANDS"][1] = islands_text([island.path for island in islands])
    set_depth(cycle, floor, depth)
    return cycle


def pocket_path(contour, islands, tool_radius, higher):
    # the path of the pocket: past the open sides by the tool radius, or by the diameter if the tool doesn't get into a
    # sharp corner between a wall and an open side otherwise
    standing = CrossSection()
    for island in islands:
        standing += area_of(island.path.points())
    surface = (area_of(contour.path.points()) - standing).offset(-TOUCH)
    best, least, problem = None, np.inf, None
    outlines = [(contour.path, contour.segment_open)]
    straight = across_gaps(contour.path, contour.segment_open)
    if straight is not None:
        outlines.insert(0, straight)
    for (outline, is_open), distance in product(outlines, (tool_radius + PAST_EDGE, 2 * tool_radius + PAST_EDGE)):
        try:
            path = over_open_sides(outline, is_open, distance)
        except PathError as error:
            problem = problem or error
            continue
        cleared = area_of(path.points()) - standing
        if (cleared.offset(-TOUCH) ^ higher).area() > TOUCH ** 2:
            continue
        reached = cleared.offset(-tool_radius, JoinType.Round, 2, 96).offset(tool_radius, JoinType.Round, 2, 96)
        left = (surface - reached).area()
        if left < least - LEFT_OVER:
            best, least = path, left
    if best is None:
        raise problem or PathError(tr("The tool doesn't fit beside this surface, it would cut into the part. Use a smaller "
                                      "tool."))
    return best


def outline_points(path):
    # points of the path, with the outermost ones of its arcs along X and Y
    points = [path.points()]
    for segment in path.segments:
        if segment.is_arc():
            sides = segment.center + segment.radius() * np.array([(1, 0), (0, 1), (-1, 0), (0, -1)], dtype=float)
            points.append(sides[np.linalg.norm(segment.nearest(sides) - sides, axis=1) < 1e-6])
    return np.vstack(points)


def set_depth(cycle, floor, depth):
    cycle.params["Z"][1] = round(floor, 4) + 0.0
    cycle.params["STOCK_Z"][1] = round(depth, 4)


def rectangle_cycle(start, end, width, floor, depth):
    cycle = CycleMillFace()
    for key, value in zip(("X_START", "Y_START", "X_END", "Y_END", "WIDTH"), (*start, *end, width)):
        cycle.params[key][1] = round(float(value), 4) + 0.0
    set_depth(cycle, floor, depth)
    return cycle


def area_of(points):
    return CrossSection([np.asarray(points, dtype=float)], fillrule=FillRule.EvenOdd)


def corners(start, end, width):
    side = left_normal(unit(end - start)) * width
    return np.array([start, end, end + side, start + side])


def rectangle(points):
    # the smallest rectangle around points: (start, end, width to the left), along its longer side. Along X and Y if
    # no other one is clearly smaller
    hull = CrossSection.hull_points(points).to_polygons()[0]
    edges = np.roll(hull, -1, axis=0) - hull
    angles = np.arctan2(edges[:, 1], edges[:, 0])[np.linalg.norm(edges, axis=1) > 1e-6] % (np.pi / 2)
    best, best_area = None, np.inf
    for angle in (0.0, *angles):
        u = np.array([np.cos(angle), np.sin(angle)])
        n = left_normal(u)
        (s0, s1), (t0, t1) = ((values.min(), values.max()) for values in (points @ u, points @ n))
        if (s1 - s0) * (t1 - t0) < 0.999 * best_area:
            best_area = (s1 - s0) * (t1 - t0)
            if s1 - s0 >= t1 - t0:
                best = s0 * u + t0 * n, s1 * u + t0 * n, t1 - t0
            else:
                best = s1 * u + t0 * n, s1 * u + t1 * n, s1 - s0
    return best


def free_rectangle(points, tool_radius, higher, stock):
    # the rectangle for Face Surface, over the whole stock if the surface is most of it. None if the tool would touch
    # the part around it, or go down in the stock instead of beside it
    reach = 2 * tool_radius + SAFE_DISTANCE_XY + PAST_EDGE # how far the tool gets past the edges
    block = None
    found = [rectangle(points)]
    if stock is not None:
        low, high = stock
        block = CrossSection.square(tuple((high - low).tolist())).translate(tuple(low.tolist()))
        if area_of(corners(*found[0])).area() >= WHOLE_STOCK * block.area():
            around = np.vstack((points, [low, high]))
            low, high = around.min(axis=0), around.max(axis=0)
            found.insert(0, rectangle(np.array([low, (high[0], low[1]), high, (low[0], high[1])])))
    for candidate in found:
        area = area_of(corners(*candidate))
        swept = area_of(grown(candidate, reach))
        beside = area_of(grown(candidate, SAFE_DISTANCE_XY - PAST_EDGE))
        if (swept ^ higher).area() < TOUCH ** 2 and (block is None or ((block - beside) ^ swept).area() < TOUCH ** 2):
            return candidate
    return None


def grown(found, distance):
    # corners of the rectangle with its sides moved out
    start, end, width = found
    u = unit(end - start)
    n = left_normal(u)
    return corners(start - distance * (u + n), end + distance * (u - n), width + 2 * distance)


def material_above(triangles, z):
    # the area in XY where the part is higher than z
    low = triangles[..., 2].min(axis=1)
    high = triangles[..., 2].max(axis=1)
    polygons = [triangle[:, :2] for triangle in triangles[low >= z]]
    for triangle in triangles[(low < z) & (high > z)]: # the part of it above z
        polygon = []
        for a, b in zip(triangle, np.roll(triangle, -1, axis=0)):
            if a[2] >= z:
                polygon.append(a[:2])
            if (a[2] >= z) != (b[2] >= z):
                polygon.append((a + (b - a) * (z - a[2]) / (b[2] - a[2]))[:2])
        polygons.append(np.array(polygon))
    turned = []
    for polygon in polygons:
        x, y = polygon.T
        area = np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
        if abs(area) > 1e-9: # not a vertical one
            turned.append(polygon if area > 0 else polygon[::-1])
    return CrossSection(turned, fillrule=FillRule.NonZero) if turned else CrossSection()


def across_gaps(path, is_open):
    # (the path straight on across open gaps in an edge, e.g. a hole on it, open per segment), None if it has none
    segments, flags = list(path.segments), list(is_open)
    if all(flags) or not any(flags):
        return None
    first = next(i for i in range(len(flags)) if flags[i - 1] and not flags[i])
    segments, flags = segments[first:] + segments[:first], flags[first:] + flags[:first]
    result, opened, index, found = [], [], 0, False
    while index < len(segments):
        end = index
        while end < len(segments) and flags[end]:
            end += 1
        if end > index: # an open part between two edges
            if in_line(segments[index - 1], segments[end % len(segments)]):
                result.append(Segment(segments[index].start, segments[end - 1].end))
                opened.append(False)
                found = True
            else:
                result += segments[index:end]
                opened += [True] * (end - index)
            index = end
        else:
            result.append(segments[index])
            opened.append(False)
            index += 1
    return (Path(result), opened) if found else None


def over_open_sides(path, is_open, distance):
    """
    The closed path with its open sides (is_open per segment) moved out by distance, the others stay where they are and
    get longer up to them. Raises PathError where that isn't possible.
    """
    segments, flags = list(path.segments), list(is_open)
    if path.signed_area() < 0:
        path = path.reversed()
        segments, flags = list(path.segments), flags[::-1]
    if not any(flags):
        return path
    if all(flags):
        loops = path.offsets(-distance)
        outer = max(loops, key=lambda loop: abs(loop.signed_area()), default=None)
        if outer is None:
            raise PathError(tr("The open sides of this surface can't be lengthened for the tool."))
        return outer
    first = next(i for i in range(len(flags)) if flags[i - 1] and not flags[i]) # starts with a wall
    segments, flags = segments[first:] + segments[:first], flags[first:] + flags[:first]
    moved = []
    for segment, out in zip(segments, flags):
        if out and segment.is_arc() and not segment.ccw and segment.radius() <= distance:
            raise PathError(tr("The open sides of this surface can't be lengthened for the tool."))
        moved.append(segment.offset(-distance) if out else Segment(segment.start, segment.end, segment.center, segment.ccw))
    joints = []
    for i, segment in enumerate(segments):
        k = (i + 1) % len(segments)
        joints.append(joint(segment, segments[k], moved[i], moved[k], flags[i], flags[k], distance))
    result = []
    for i, segment in enumerate(moved):
        start, end = joints[i - 1][-1], joints[i][0]
        if not segment.is_arc() and np.dot(end - start, segment.end - segment.start) <= 0:
            raise PathError(tr("The open sides of this surface can't be lengthened for the tool."))
        result.append(Segment(start, end, segment.center, segment.ccw))
        points = joints[i]
        if len(points) == 2 and np.linalg.norm(points[1] - points[0]) > 1e-6:
            corner = segments[i].end if flags[i] and flags[(i + 1) % len(flags)] else None
            result.append(Segment(points[0], points[1], corner)) # an arc around a corner, a line beside a wall
    return Path(result)


def joint(before, after, moved_before, moved_after, open_before, open_after, distance):
    # where the moved segments meet: [point], or [end of the first, start of the second] with a piece between them
    ends = [moved_before.end, moved_after.start]
    if np.linalg.norm(ends[1] - ends[0]) < 1e-6:
        return ends[:1]
    a, b = before.tangent_end(), after.tangent_start()
    turn = cross(a, b)
    if open_before and open_after and turn > 0:
        return ends
    if not before.is_arc() and not after.is_arc() and abs(turn) > 0.17: # 10 degrees
        return [ends[0] + a * cross(ends[1] - ends[0], b) / turn]
    if open_before != open_after:
        # a straight wall goes on to the moved arc
        wall, arc, point, direction = (after, moved_before, after.start, b) if open_before else (before, moved_after, before.end, a)
        if not wall.is_arc() and arc.is_arc():
            sign = -1 if open_before else 1
            hits = [hit for hit in line_circle(point, direction, arc.center, arc.radius())
                    if np.dot(hit - point, direction) * sign > 0]
            if hits:
                hit = min(hits, key=lambda hit: np.linalg.norm(hit - point))
                if np.linalg.norm(hit - point) < 6 * distance: # not along a side nearly in line with the wall
                    return [hit]
    if open_before and open_after:
        raise PathError(tr("The open sides of this surface can't be lengthened for the tool."))
    return ends
