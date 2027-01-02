import numpy as np
from manifold3d import CrossSection, FillRule

from Backend.contourPocket import islands_text
from Backend.Cycles.cycleDrillHole import CycleDrillHole
from Backend.Cycles.cycleDrillPoints import CycleDrillPoints, points_text
from Backend.Cycles.cycleMillCircularPocket import CycleMillCircularPocket
from Backend.Cycles.cycleMillContourPocket import CycleMillContourPocket
from Backend.Cycles.cycleMillProfile import CycleMillProfile
from Backend.dxfDrawing import middle_point
from Backend.faceCut import face_cycle, material_above
from Backend.i18n import tr
from Backend.openProfile import fit_to_part
from Backend.profilePath import PathError
from Backend.undercut import undercut_cycles


# Makes cycles from the contours chosen in a drawing (CycleDxfDrawing). A cycle gets a copy of the geometry in its own
# parameters, so it can be changed like any other one and doesn't follow the drawing.

# what a contour can become, the closed ones first
POCKET, FACE, INSIDE, OUTSIDE, DRILL, LEFT, RIGHT = "pocket", "face", "inside", "outside", "drill", "left", "right"
UNDERCUT = "undercut" # the edges of a surface under other material
INSIDE_TOLERANCE = 0.01 # how far a contour can stick out of one it is inside
SAME_SIZE = 0.01 # between the radii of circles that are equal holes


class Contour:
    """A path of the drawing in program coordinates."""
    def __init__(self, path, height = None, open_sides = (False,)):
        self.path = path
        self.height = height # of a contour of a STEP part: its floor below the top of the part, else None
        self.open_side = any(open_sides) # a floor of the part ends there without a wall, at least on one side
        self.segment_open = [False] * len(path.segments) # which segments are such sides
        self.segment_covered = [False] * len(path.segments) # which ones lie under other material of the part
        self.falls = all(open_sides) # on all sides: e.g. a hole in the floor of a pocket, not an island
        self.closed = path.closed()
        self.circle = path.circle() # (center, radius) of a full circle, also one of several arcs, else None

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

    def covered(self):
        return any(self.segment_covered)

    def possible(self, kind):
        if kind == UNDERCUT:
            return self.covered()
        if self.covered() and kind not in (POCKET, FACE):
            return False # a normal tool would cut into the material above, a pocket only clears what is free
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

    def cycle(self, kind, top, tool_radius, islands = (), above = 0.0, solid = None):
        # the new cycle, its material begins at the height top, or so much above the top of a part. islands: the Contours
        # that stay standing in a pocket. solid: triangles of the part, an open profile is fitted to it (raises PathError)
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
        if self.height is not None and self.height < 0:
            # from the top of the part, also where another cycle has removed some of it: that is never too little
            cycle.params["STOCK_Z"][1] = round(above - self.height, 4)
            top += above
        cycle.params["Z"][1] = round(top - cycle.value("STOCK_Z"), 4) + 0.0
        if kind in (LEFT, RIGHT) and solid is not None and self.height is not None:
            try:
                fit_to_part(cycle, tool_radius, solid)
            except PathError:
                # the part is on this side: say so if the tool fits on the other one
                cycle.params["RIGHT"][1] = 1 if kind == LEFT else 0
                try:
                    fit_to_part(cycle, tool_radius, solid)
                except PathError:
                    pass
                else:
                    raise PathError(tr("Left of the line, seen along its arrow, is the part. Use Profile Right, the tool fits there.")
                                    if kind == LEFT else
                                    tr("Right of the line, seen along its arrow, is the part. Use Profile Left, the tool fits there.")) from None
                raise
        return cycle


def drill_cycles(contours, top, tool_radius, above = 0.0):
    # the cycles that drill the circles among the contours, see Contour.cycle: one for all of the same depth
    depths = {}
    for contour in contours:
        depths.setdefault(None if contour.height is None else round(contour.height, 4), []).append(contour)
    cycles = []
    for same in depths.values():
        cycle = same[0].cycle(DRILL, top, tool_radius, above=above)
        if len(same) > 1:
            single, cycle = cycle, CycleDrillPoints()
            cycle.params["POINTS"][1] = points_text([contour.circle[0] for contour in same])
            for key in ("Z", "STOCK_Z"):
                cycle.params[key][1] = single.params[key][1]
        cycles.append(cycle)
    return cycles


class ContourSelection:
    """The elements chosen in a drawing, a click takes the whole contour."""
    frame = None # of a side of the part (Backend/sideSelection.py), None: that of the drawing in the program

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
        if not add:
            self.elements, self.clicked = set(chosen), [element]
        elif element in self.elements:
            self.elements -= chosen
            self.clicked = [index for index in self.clicked if index not in chosen]
        else:
            self.elements |= chosen
            self.clicked.append(element)

    def add_equal_circles(self):
        # chooses all holes of the drawing with the size of a chosen circle too, of those on each other the lowest one.
        # In a part not the circles around a stem
        sizes = [contour.circle[1] for contour in self.contours() if contour.circle is not None]
        taken = [contour.circle[0] for contour in self.contours() if contour.circle is not None]
        drawing = self.cycle.shown()
        matrix, offset = self.cycle.placement()
        found = []
        for group, path in drawing.loops():
            if group & self.elements or not all(drawing.segments[index].is_arc() for index in group):
                continue
            contour = self.contour(path.transformed(lambda p: matrix @ p + offset, lambda v: matrix @ v), group)
            if contour.possible(DRILL) and any(abs(contour.circle[1] - size) < SAME_SIZE for size in sizes):
                found.append((contour.height or 0.0, min(group), group, contour.circle))
        solid = self.cycle.solid() if found and drawing.part is not None else None
        standing = {} # height: the area of the part above it
        for height, first, group, (center, radius) in sorted(found, key=lambda entry: entry[:2]):
            if any(np.linalg.norm(center - other) < INSIDE_TOLERANCE for other in taken):
                continue
            taken.append(center) # a stem has its top edge there too
            if solid is not None:
                if height not in standing:
                    standing[height] = material_above(solid[0], self.cycle.value("Z") + height + INSIDE_TOLERANCE)
                hole = CrossSection.circle(0.8 * radius, 32).translate(tuple(float(value) for value in center))
                if (hole ^ standing[height]).area() > 0.01 * hole.area():
                    continue
            self.elements |= group
            self.clicked.append(first)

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
            found.append((order[0] if order else len(self.clicked), self.contour(path, group)))
        return [contour for _, contour in sorted(found, key=lambda entry: entry[0])]

    def contour(self, path, group):
        # the Contour of a path of these elements
        drawing = self.cycle.shown()
        height = drawing.height(min(group))
        contour = Contour(path, None if height is None else height * self.cycle.value("SCALE"),
                          [index in drawing.open_sides for index in group])
        if contour.open_side or group & drawing.covered:
            matrix, offset = self.cycle.placement()
            indices = list(group)
            middles = np.array([matrix @ middle_point(drawing.segments[index]) + offset for index in indices])
            source = [indices[int(np.argmin(np.linalg.norm(middles - middle_point(segment), axis=1)))]
                      for segment in path.segments]
            contour.segment_open = [index in drawing.open_sides for index in source]
            contour.segment_covered = [index in drawing.covered for index in source]
        return contour

    def free_parts(self, contour):
        # what the tool sees from above of a surface that is partly covered: [(Contour, its islands)]
        drawing = self.cycle.shown()
        matrix, offset = self.cycle.placement()
        loops = []
        for height, path, opened in drawing.free:
            height *= self.cycle.value("SCALE")
            if abs(height - contour.height) > 1e-6:
                continue
            loop = Contour(path.transformed(lambda p: matrix @ p + offset, lambda v: matrix @ v), height, opened)
            loop.segment_open = list(opened)
            if loop.inside(contour) or abs(loop.section().area() - contour.section().area()) < 1e-3:
                loops.append(loop)
        around = {loop: [other for other in loops if other is not loop and loop.inside(other)] for loop in loops}
        return [(loop, [other for other in loops if loop in around[other] and len(around[other]) == len(around[loop]) + 1
                        and not other.falls]) for loop in loops if len(around[loop]) % 2 == 0]

    def undercut_cycles(self, tool):
        # the cycles for the covered edges of the chosen contours, raises PathError
        drawing = self.cycle.shown()
        solid = self.cycle.solid()
        if solid is None:
            raise PathError(tr("STEP files need the Python package cadquery-ocp-novtk (see requirements.txt)."))
        matrix, offset = self.cycle.placement()
        cycles = []
        for group, path in drawing.loops():
            picked = group & self.elements
            if not picked & drawing.covered or not group <= drawing.surfaces:
                continue
            surface = self.contour(path.transformed(lambda p: matrix @ p + offset, lambda v: matrix @ v), group)
            middles = np.array([matrix @ middle_point(drawing.segments[index]) + offset for index in picked])
            chosen = [bool(np.linalg.norm(middles - middle_point(segment), axis=1).min() < INSIDE_TOLERANCE)
                      for segment in surface.path.segments]
            free = [loop for outer, islands in self.free_parts(surface) for loop in (outer, *islands)]
            cycles += undercut_cycles(surface, free, chosen, self.cycle.value("Z"), tool, solid[0])
        return cycles

    def faces(self):
        """
        The surfaces of the chosen closed contours to mill flat: [(Contour, its islands)]. In a part an edge also belongs to
        the walls and holes beside a surface and lies over others: a contour that isn't around a surface stands for the
        highest surface with an edge there.
        """
        drawing = self.cycle.shown()
        if drawing is None or self.cycle.value("SCALE") <= 0:
            return []
        if drawing.part is None:
            return [(contour, ()) for contour in self.contours() if contour.closed]
        if not drawing.surfaces:
            return []
        self.elements &= set(drawing.shown)
        matrix, offset = self.cycle.placement()
        surfaces = [(group, path) for group, path in drawing.loops() if group <= drawing.surfaces]
        found = []
        for chosen in drawing.chains(self.elements):
            match = next((loop for loop in surfaces if loop[0] == chosen), None)
            if match is None:
                clicked = [index for index in self.clicked if index in chosen] or sorted(chosen)
                point = middle_point(drawing.segments[clicked[-1]])
                there = [loop for loop in surfaces if loop[1].distances(np.array([point]))[0] < INSIDE_TOLERANCE]
                match = max(there, key=lambda loop: drawing.height(min(loop[0])), default=None)
            if match is not None and match not in found:
                found.append(match)
        result = []
        for group, path in found:
            contour = self.contour(path.transformed(lambda p: matrix @ p + offset, lambda v: matrix @ v), group)
            result += self.free_parts(contour) if contour.covered() else [(contour, self.others_inside(contour, ())[0])]
        return result

    def face_cycles(self, tool_radius, stock, stock_top = None):
        # the cycles that mill the surfaces flat, raises PathError. stock: the defined Stock in the coordinates of the
        # drawing, else None, stock_top: its top where only that is known
        faces = self.faces()
        if not faces:
            return []
        solid = self.cycle.solid()
        if solid is None and faces[0][0].height is not None:
            raise PathError(tr("STEP files need the Python package cadquery-ocp-novtk (see requirements.txt)."))
        block = None
        if solid is not None:
            solid = solid[0]
            points = solid.reshape(-1, 3)
            block = points[:, :2].min(axis=0), points[:, :2].max(axis=0) # the raw material is at least as big
            if stock is not None:
                block, stock_top = (stock.low()[:2], stock.high()[:2]), float(stock.z_top)
        return [face_cycle(contour, islands, self.cycle.value("Z"), tool_radius, solid, block, stock_top)
                for contour, islands in faces]

    def pockets(self):
        """
        The pockets of the chosen closed contours: ([(Contour, its islands)], the number of lines inside them that can't
        be islands because they are open or branch). Where chosen contours lie inside each other they are pocket and
        island in turns. Else every closed contour of the drawing directly inside a pocket is an island. In a part only
        contours at the same height count, and only what stands on the floor of the pocket is an island.
        """
        chosen = [contour for contour in self.contours() if contour.closed]
        around = {contour: [other for other in chosen if other is not contour and contour.height == other.height
                            and contour.inside(other)] for contour in chosen}
        if any(around.values()):
            pockets = [contour for contour in chosen if len(around[contour]) % 2 == 0]
            return [(pocket, [contour for contour in chosen if len(around[contour]) == len(around[pocket]) + 1
                              and pocket in around[contour]]) for pocket in pockets], 0
        result, lost = [], 0
        for contour in chosen:
            if contour.covered():
                result += self.free_parts(contour)
                continue
            islands, open_lines = self.others_inside(contour)
            result.append((contour, islands))
            lost += open_lines
        return result, lost

    def others_inside(self, contour, without = None):
        # (the closed contours of the drawing directly inside a contour, the number of its other lines inside it).
        # without: elements that don't count, None: the chosen ones
        without = self.elements if without is None else without
        drawing = self.cycle.shown()
        matrix, offset = self.cycle.placement()
        height = None if contour.height is None else contour.height / self.cycle.value("SCALE")
        others = [index for index in drawing.shown if index not in without
                  and (height is None or abs(drawing.height(index) - height) < 1e-6)]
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
                other = self.contour(path, group)
                if not other.falls and other.inside(contour):
                    found.append(other)
            else:
                lost += contour.contains(matrix @ drawing.segments[min(group)].start + offset)
        return [island for island in found if not any(island.inside(other) for other in found if other is not island)], lost


def lowest_element_at(drawing, point, tolerance):
    # the element at a point of the drawing, the lowest of those on each other: the floor of the wall there. -1: none
    starts, ends, owners = drawing.pieces()
    if not len(owners):
        return -1
    steps = ends - starts
    along = np.sum((point - starts) * steps, axis=1) / np.maximum(np.sum(steps ** 2, axis=1), 1e-12)
    distances = np.linalg.norm(starts + np.clip(along, 0, 1)[:, None] * steps - point, axis=1)
    near = np.flatnonzero(distances <= distances.min() + tolerance / 10)
    if distances.min() > tolerance:
        return -1
    return int(owners[near[np.argmin(drawing.piece_heights()[near])]])


def seen_at(drawing, height, point):
    # whether a point of a partly covered floor is in the part of it that is seen from above
    return sum(Contour(path).contains(point) for z, path, _ in drawing.free if abs(z - height) < 1e-6) % 2 == 1


def surface_at(drawing, point, height = None, tolerance = 0.0):
    """
    An element around the surface of a part at a point of the drawing, -1 beside the part and in a hole: the innermost
    contour around the point has to be one of a surface. With a height only the contours there count, so it is found
    under other material too.
    """
    if drawing is None or not drawing.surfaces:
        return -1
    around = [(abs(path.signed_area()), group) for group, path in drawing.loops() if Contour(path).contains(point)
              and (abs(drawing.height(min(group)) - height) <= tolerance if height is not None else
                   not group & drawing.covered or seen_at(drawing, drawing.height(min(group)), point))]
    if not around:
        return -1
    smallest = min(area for area, _ in around)
    groups = [group for area, group in around if area < 1.001 * smallest and group <= drawing.surfaces]
    return min(max(groups, key=lambda group: drawing.height(min(group)))) if groups else -1
