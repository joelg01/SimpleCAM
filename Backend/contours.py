import numpy as np

from Backend.Cycles.cycleDrillHole import CycleDrillHole
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket
from Backend.Cycles.cycleMillProfile import CycleMillProfile
from Backend.profilePath import PathError


# Makes cycles from the contours chosen in a drawing (CycleDxfDrawing). A cycle gets a copy of the geometry in its own
# parameters, so it can be changed like any other one and doesn't follow the drawing.

# what a contour can become, the closed ones first
POCKET, INSIDE, OUTSIDE, DRILL, LEFT, RIGHT = "pocket", "inside", "outside", "drill", "left", "right"
CIRCLE_TOLERANCE = 1e-3 # between the centers and radii of arcs that are one circle


class Contour:
    """A path of the drawing in program coordinates."""
    def __init__(self, path):
        self.path = path
        self.closed = path.closed()
        self.circle = self.find_circle() # (center, radius) of a full circle, also one of several arcs, else None

    def find_circle(self):
        segments = self.path.segments
        if not self.closed or not all(segment.is_arc() for segment in segments):
            return None
        center, radius = segments[0].center, segments[0].radius()
        if any(np.linalg.norm(s.center - center) > CIRCLE_TOLERANCE or abs(s.radius() - radius) > CIRCLE_TOLERANCE
               or s.ccw != segments[0].ccw for s in segments):
            return None
        return center, radius

    def contains(self, point):
        # whether a point lies inside a closed contour
        points = self.path.points()
        x0, y0 = points.T
        x1, y1 = np.roll(points, -1, axis=0).T
        crossing = (y0 > point[1]) != (y1 > point[1])
        x = x0[crossing] + (point[1] - y0[crossing]) * (x1 - x0)[crossing] / (y1 - y0)[crossing]
        return bool(np.count_nonzero(x > point[0]) % 2)

    def possible(self, kind):
        if kind in (LEFT, RIGHT):
            return not self.closed
        return self.closed and (kind != DRILL or self.circle is not None)

    def path_for(self, cycle):
        # the text for the path of a Mill Profile cycle. A closed contour keeps the side of a closed path it replaces
        # (inside or outside), else its inside gets milled
        path = self.path
        if self.closed:
            inside = True
            try:
                old = cycle.path()
                if old.closed():
                    inside = (old.signed_area() > 0) == (cycle.side() > 0)
            except PathError:
                pass
            if (path.signed_area() > 0) != (inside == (cycle.side() > 0)):
                path = path.reversed()
        return path.text()

    def cycle(self, kind, top, tool_radius):
        # the new cycle, its material begins at the height top
        if kind == DRILL or (kind == POCKET and self.circle is not None):
            center, radius = self.circle
            if kind == DRILL:
                cycle = CycleDrillHole()
                keys = ("X", "Y")
            else:
                cycle = CycleMillCircularPocket()
                keys = ("X_START", "Y_START")
                cycle.params["DIAMETER"][1] = round(2 * float(radius), 4)
            for key, value in zip(keys, center):
                cycle.params[key][1] = round(float(value), 4) + 0.0
        else:
            cycle = CycleMillProfile()
            path = self.path
            if self.closed:
                # the material on the left of the path: the inside of a counter-clockwise one
                if (path.signed_area() > 0) != (kind != OUTSIDE):
                    path = path.reversed()
                points = path.points()
                # one tool diameter wide, or for a pocket as far as the middle can be from the wall
                width = 2 * tool_radius
                if kind == POCKET:
                    width = max(width, float((points.max(axis=0) - points.min(axis=0)).min()) / 2)
                cycle.params["STOCK_XY"][1] = round(width, 3)
            elif kind == RIGHT:
                cycle.params["RIGHT"][1] = 1
            cycle.params["PATH"][1] = path.text()
        cycle.params["Z"][1] = round(top - cycle.value("STOCK_Z"), 4)
        return cycle


class ContourSelection:
    """The elements chosen in a drawing, a click takes the whole contour."""
    def __init__(self, cycle):
        self.cycle = cycle # the CycleDxfDrawing
        self.key = cycle.drawing.key() if cycle.drawing is not None else None
        self.elements = set() # indices of the segments of the drawing
        self.clicked = [] # the elements in the order they were clicked, a closed path starts at the last one of it

    def fits(self, cycle):
        # whether it still belongs to the cycle, which can have got another drawing
        return cycle is self.cycle and cycle.drawing is not None and cycle.drawing.key() == self.key

    def click(self, element, add = False, single = False):
        # add: to the others, or removes it again. single: only this element of its contour. element -1: none
        drawing = self.cycle.shown()
        if element < 0:
            if not add:
                self.elements, self.clicked = set(), []
            return
        chosen = {element} if single else drawing.contour(element)
        if not add and not single:
            self.elements, self.clicked = set(chosen), [element]
        elif element in self.elements:
            self.elements -= chosen
            self.clicked = [index for index in self.clicked if index not in chosen]
        else:
            self.elements |= chosen
            self.clicked.append(element)

    def contours(self):
        # the Contours in the order they were clicked, raises PathError if elements branch
        drawing = self.cycle.shown()
        if drawing is None or self.cycle.value("SCALE") <= 0:
            return []
        self.elements &= set(drawing.shown) # a layer can have been turned off
        matrix, offset = self.cycle.placement()
        found = []
        for group in drawing.chains(self.elements):
            order = [number for number, index in enumerate(self.clicked) if index in group]
            first = self.clicked[order[-1]] if order else min(group)
            path = drawing.path(group, first).transformed(lambda p: matrix @ p + offset, lambda v: matrix @ v)
            found.append((order[0] if order else len(self.clicked), Contour(path)))
        return [contour for _, contour in sorted(found, key=lambda entry: entry[0])]

    def has_islands(self, contours):
        # whether a shown element that isn't chosen lies inside one of the closed contours
        drawing = self.cycle.shown()
        matrix, offset = self.cycle.placement()
        starts = [matrix @ drawing.segments[index].start + offset for index in drawing.shown if index not in self.elements]
        return any(contour.contains(start) for contour in contours if contour.closed for start in starts)


def nested(contours):
    # whether one of the closed contours lies inside another one
    closed = [contour for contour in contours if contour.closed]
    return any(a is not b and a.contains(b.path.start) for a in closed for b in closed)
