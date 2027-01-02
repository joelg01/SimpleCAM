from itertools import product

import numpy as np
from manifold3d import CrossSection, FillRule

from Backend.cycleMoves import SAFE_DISTANCE_XY
from Backend.faceCut import ABOVE, TOUCH, material_above
from Backend.i18n import tr
from Backend.profilePath import Path, PathError, Segment


# Fits an open Mill Profile along chosen lines of a STEP part to the part: at an inside corner the tool can't go to the end
# of the line, it would cut into the next wall.

STOCK_STEPS = (1.0, 0.6, 0.4, 0.2, 0.1) # parts of Stock in XY that are tried where the room beside the line is narrow
CORNER = 1.5 # tool radii taken off at one end at first, enough for a corner up to about 70 degrees
LONGEST = 0.49 # part of a line that can be taken off at one end
STEPS = 14 # of the search for how much has to be taken off
MARGIN = TOUCH + 0.005 # mm taken off more than that: what the check tolerates, and the path is written with rounded numbers


def fit_to_part(cycle, tool_radius, solid):
    """
    Shortens the path of a CycleMillProfile at its ends, and its Stock in XY, until the tool keeps clear of the part. solid:
    triangles (n, 3, 3) in program coordinates. Raises PathError if it doesn't fit, e.g. on the wrong side of the line
    """
    path = cycle.path()
    higher = material_above(solid, cycle.value("Z") + ABOVE)
    wanted = cycle.value("STOCK_XY")
    longest = [path.segments[0].length() * LONGEST, path.segments[-1].length() * LONGEST]
    corner = [min(CORNER * tool_radius, length) for length in longest]

    def clear(start, end, stock):
        # where the middle of the tool goes: from the wall to where it goes down beside the material
        line = shortened(path, start, end)
        try:
            near, far = (line.offset(cycle.side() * (tool_radius + away)).points() for away in (0.0, stock + SAFE_DISTANCE_XY))
        except PathError:
            return False
        area = CrossSection([np.vstack((near, far[::-1]))], fillrule=FillRule.NonZero)
        if area.is_empty() or area.area() < 1e-9:
            area = CrossSection([np.vstack((far, near[::-1]))], fillrule=FillRule.NonZero)
        return (area.offset(tool_radius - TOUCH) ^ higher).area() < TOUCH ** 2

    # rather a narrower Stock in XY than a line that is much shorter than the corners need
    for lengths, stock in product((corner, longest), (wanted * part for part in STOCK_STEPS)):
        if clear(0.0, 0.0, stock):
            start = end = 0.0
        elif clear(*lengths, stock):
            start = least(lambda value: clear(value, lengths[1], stock), lengths[0])
            end = least(lambda value: clear(start, value, stock), lengths[1])
        else:
            continue
        cycle.params["PATH"][1] = shortened(path, start, end).text()
        cycle.params["STOCK_XY"][1] = round(stock, 3)
        return
    raise PathError(tr("The tool doesn't fit on this side of the line, it would cut into the part. Choose the other side or a "
                       "smaller tool."))


def least(fits, most):
    # the smallest value that fits, most does
    if fits(0.0):
        return 0.0
    low, high = 0.0, most
    for _ in range(STEPS):
        middle = (low + high) / 2
        low, high = (low, middle) if fits(middle) else (middle, high)
    return min(high + MARGIN, most)


def shortened(path, start, end):
    # an open path with these lengths taken off its first and last segment
    segments = list(path.segments)
    if start > 0:
        first = segments[0]
        segments[0] = Segment(along(first, start), first.end, first.center, first.ccw)
    if end > 0:
        last = segments[-1]
        segments[-1] = Segment(last.start, along(last.reversed(), end), last.center, last.ccw)
    return Path(segments)


def along(segment, distance):
    # the point of a segment this far from its start
    if not segment.is_arc():
        return segment.start + segment.tangent_start() * distance
    angle = distance / segment.radius() * (1 if segment.ccw else -1)
    c, s = np.cos(angle), np.sin(angle)
    return segment.center + np.array([[c, -s], [s, c]]) @ (segment.start - segment.center)
