import numpy as np
from manifold3d import CrossSection, FillRule

from Backend.contourPocket import islands_text
from Backend.Cycles.cycleDrillHole import CycleDrillHole
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket
from Backend.Cycles.cycleMillContourPocket import CycleMillContourPocket
from Backend.Cycles.cycleMillProfile import CycleMillProfile
from Backend.profilePath import PathError


# Makes cycles from the contours chosen in a drawing (CycleDxfDrawing). A cycle gets a copy of the geometry in its own
# parameters, so it can be changed like any other one and doesn't follow the drawing.

# what a contour can become, the closed ones first
POCKET, INSIDE, OUTSIDE, DRILL, LEFT, RIGHT = "pocket", "inside", "outside", "drill", "left", "right"
INSIDE_TOLERANCE = 0.01 # how far a contour can stick out of one it is inside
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

    def bounds(self):
        points = self.path.points()
        return points.min(axis=0), points.max(axis=0)

    def section(self):
        # the area inside a closed contour
        return CrossSection([self.path.points()], fillrule=FillRule.EvenOdd)

    def inside(self, other):
        # whether this closed contour lies completely inside another one, they can touch
        low, high = self.bounds()
        other_low, other_high = other.bounds()
        if np.any(low < other_low - INSIDE_TOLERANCE) or np.any(high > other_high + INSIDE_TOLERANCE):
            return False
        area = self.section()
        size = area.area()
        return size < 0.999 * other.section().area() and (area - other.section()).area() <= 1e-3 * size

    def possible(self, kind):
        if kind in (LEFT, RIGHT):
            return not self.closed
        return self.closed and (kind != DRILL or self.circle is not None)

    def path_for(self, cycle):
        # the path for a Mill Profile cycle. A closed contour keeps the side of a closed path it replaces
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
        return path

    def cycle(self, kind, top, tool_radius, islands = ()):
        # the new cycle, its material begins at the height top. islands: the Contours that stay standing in a pocket
        if kind == POCKET and (islands or self.circle is None):
            cycle = CycleMillContourPocket()
            cycle.params["PATH"][1] = self.path.text()
            cycle.params["ISLANDS"][1] = islands_text([island.path for island in islands])
        elif kind in (DRILL, POCKET):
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
                cycle.params["STOCK_XY"][1] = round(2 * tool_radius, 3) # one tool diameter wide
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

    def pockets(self):
        """
        The pockets of the chosen closed contours: ([(Contour, its islands)], the number of lines inside them that can't
        be islands because they are open or branch). Where chosen contours lie inside each other they are pocket and
        island in turns. Else every closed contour of the drawing directly inside a pocket is an island.
        """
        chosen = [contour for contour in self.contours() if contour.closed]
        around = {contour: [other for other in chosen if other is not contour and contour.inside(other)] for contour in chosen}
        if any(around.values()):
            pockets = [contour for contour in chosen if len(around[contour]) % 2 == 0]
            return [(pocket, [contour for contour in chosen if len(around[contour]) == len(around[pocket]) + 1
                              and pocket in around[contour]]) for pocket in pockets], 0
        result, lost = [], 0
        for contour in chosen:
            islands, open_lines = self.others_inside(contour)
            result.append((contour, islands))
            lost += open_lines
        return result, lost

    def others_inside(self, contour):
        # (the closed contours of the drawing directly inside a contour, the number of its other lines inside it)
        drawing = self.cycle.shown()
        matrix, offset = self.cycle.placement()
        others = [index for index in drawing.shown if index not in self.elements]
        if not others:
            return [], 0
        starts = np.array([drawing.segments[index].start for index in others]) @ matrix.T + offset
        low, high = contour.bounds()
        near = np.all((starts >= low - INSIDE_TOLERANCE) & (starts <= high + INSIDE_TOLERANCE), axis=1)
        found, lost = [], 0
        for group in drawing.chains(index for index, close in zip(others, near) if close):
            try:
                path = drawing.path(group, min(group)).transformed(lambda p: matrix @ p + offset, lambda v: matrix @ v)
            except PathError:
                path = None # it branches
            if path is not None and path.closed():
                other = Contour(path)
                if other.inside(contour):
                    found.append(other)
            else:
                lost += contour.contains(matrix @ drawing.segments[min(group)].start + offset)
        return [island for island in found if not any(island.inside(other) for other in found if other is not island)], lost
