import math

import numpy as np
from manifold3d import CrossSection, Manifold, Mesh, OpType

from Backend.Cycles.cycleMillProfile import CycleMillProfile
from Backend.faceCut import material_above
from Backend.i18n import tr
from Backend.profilePath import Path, PathError, Segment, in_line, merged


# Makes the cycles that mill the edges of a surface lying under other material ("Undercut" above the views), e.g. of a
# dovetail groove, with a cutter wider than its neck. Each one is a Mill Profile with Undercut from one open side of the
# surface to the next: the cutter goes down beside the part, and the result is checked with the solid of the part.

CLEAR = 0.02 # mm the cutter may overlap the part, its solid is made of triangles
LEVELS = 7 # heights along the cutter at which it is checked
COARSE, FINE = 12, 9 # steps of the search for the smallest Offset
CIRCLE = 48 # corners of the tool


def undercut_cycles(surface, free, chosen, top, tool, solid):
    """
    surface: the Contour of the real edges, free: the Contours of the part of it that is seen from above, chosen: which
    segments of surface (None: all), solid: triangles (n, 3, 3) of the part in program coordinates. Raises PathError
    """
    if tool is None or not tool.undercuts():
        raise PathError(tr("An undercut needs a slitting, T-slot or dovetail cutter. Put a Tool Change to it below the "
                           "import. On the Cutters page its Shank Diameter is its neck, thinner than its Diameter."))
    floor = top + surface.height
    part = section_solid(solid)
    found = [run for run in runs(surface) if any(covered and (chosen is None or chosen[number])
                                                 for number, covered in run[1])]
    if not found:
        raise PathError(tr("The cutter can't get under the material from the side: the edge has no open end."))
    cycles = []
    for path, members in found:
        points = np.vstack([surface.path.segments[number].points() for number, covered in members if covered])
        width = float(np.min([contour.path.distances(points) for contour in free], axis=0).max())
        cycles.append(profile(path, width, floor, top, tool, solid, part))
    return cycles


def runs(surface):
    """
    The edges between the open sides of a surface: [(Path with the surface on its left, [(number of the segment, whether
    it is covered)])]. Two that are in line go on across the gap between them, e.g. a hole on the edge.
    """
    path = surface.path
    numbers = list(range(len(path.segments)))
    if path.signed_area() < 0:
        path, numbers = path.reversed(), numbers[::-1]
    is_open = [surface.segment_open[number] for number in numbers]
    if not any(is_open):
        return []
    first = is_open.index(True)
    order = [(first + k) % len(numbers) for k in range(1, len(numbers) + 1)] # ends with an open side
    parts, current = [], []
    for index in order:
        if is_open[index]:
            if current:
                parts.append(current)
            current = []
        else:
            current.append(index)
    parts = [(list(path.segments[index] for index in part), [(numbers[index], surface.segment_covered[numbers[index]])
                                                             for index in part]) for part in parts]
    joined = []
    for segments, members in parts:
        if joined and in_line(joined[-1][0][-1], segments[0]):
            joined[-1][0].extend([Segment(joined[-1][0][-1].end, segments[0].start), *segments])
            joined[-1][1].extend(members)
        else:
            joined.append((segments, members))
    if len(joined) > 1 and in_line(joined[-1][0][-1], joined[0][0][0]): # the list begins at a hole
        segments, members = joined.pop()
        joined[0] = (segments + [Segment(segments[-1].end, joined[0][0][0].start)] + joined[0][0], members + joined[0][1])
    return [(Path(merged(segments)), members) for segments, members in joined]


def profile(path, width, floor, top, tool, solid, part):
    # the cycle along one run, as close to the edge as the cutter gets without touching the part
    length = tool.values["cutter_length"]
    cycle = CycleMillProfile()
    values = {"PATH": path.text(), "UNDERCUT": 1, "Z": round(floor, 4) + 0.0,
              "STOCK_Z": round(min(length, max(top - floor, 0.1)), 4)}
    for key, value in values.items():
        cycle.params[key][1] = value
    levels = np.linspace(CLEAR, max(length - CLEAR, CLEAR), LEVELS)
    sections = [(tool.values["diameter"] / 2 - height * tool.taper(), part.slice(floor + height)) for height in levels]
    sections.append((tool.neck(), material_above(solid, floor + length + CLEAR)))

    def fits(offset):
        cycle.params["OFFSET"][1] = offset
        cycle.params["STOCK_XY"][1] = max(math.ceil((width - offset) * 100 - 1e-6) / 100, 0.2)
        try:
            centers = cycle.center_lines(tool)
        except PathError:
            return False
        return all((swept(center, radius - CLEAR) ^ section).area() < CLEAR ** 2
                   for center in centers for radius, section in sections if radius > CLEAR)

    good = next((width * k / COARSE for k in range(COARSE) if fits(width * k / COARSE)), None)
    if good is None:
        raise PathError(tr("T{number} doesn't fit under the material here: the cutter or its neck would cut into the part. "
                           "Use a cutter that is lower, smaller, or has a thinner neck.").format(number=tool.number))
    bad = good - width / COARSE
    if good > 0:
        for _ in range(FINE):
            middle = (good + bad) / 2
            good, bad = (middle, bad) if fits(middle) else (good, middle)
        good = math.ceil(good * 100) / 100
    fits(good) # sets the parameters
    return cycle


def section_solid(triangles):
    # the Manifold of the part, to cut it at a height
    mesh = Mesh(triangles.reshape(-1, 3).astype(np.float32), np.arange(3 * len(triangles), dtype=np.uint32).reshape(-1, 3))
    mesh.merge()
    part = Manifold(mesh)
    if part.is_empty():
        raise PathError(tr("The solid of the part isn't closed, the cutter can't be checked against it."))
    return part


def swept(points, radius):
    # the area a circle covers along a line of points
    circle = CrossSection.circle(radius, CIRCLE)
    steps = [CrossSection.batch_hull([circle.translate(tuple(a.tolist())), circle.translate(tuple(b.tolist()))])
             for a, b in zip(points, points[1:])]
    return CrossSection.batch_boolean(steps, OpType.Add) if steps else CrossSection()
