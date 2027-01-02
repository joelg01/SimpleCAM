import copy
import hashlib

import numpy as np

from Backend.arcFit import fit
from Backend.profilePath import EPS, Path, PathError, Segment, left_normal, number, unit
from Backend.i18n import tr


# Reads the lines, arcs and curves of a DXF file (ASCII) as segments of lines and arcs in mm, and joins chosen ones to
# a path for Mill Profile. Only the XY plane: Z is ignored, shapes drawn in a tilted plane are skipped.

JOIN_TOLERANCE = 0.01 # ends closer than this are connected
MIN_LENGTH = 1e-3 # shorter segments are dropped
MAX_BLOCK_DEPTH = 16 # blocks can contain blocks
UNITS = {1: (tr("inch"), 25.4), 2: (tr("feet"), 304.8), 4: ("mm", 1.0), 5: ("cm", 10.0), 6: ("m", 1000.0),
         13: (tr("micron"), 0.001), 14: ("dm", 100.0)} # $INSUNITS


class DxfError(ValueError):
    pass


class Entity:
    """The tags (code, value) of one DXF entity."""
    def __init__(self, kind):
        self.kind = kind
        self.tags = []
        self.vertices = [] # VERTEX entities of a POLYLINE
        self.content = [] # entities of a BLOCK

    def text(self, code, default = ""):
        return next((value for c, value in self.tags if c == code), default)

    def number(self, code, default = 0.0):
        value = self.text(code, None)
        return default if value is None else float(value)

    def flags(self, code = 70):
        return int(self.number(code))

    def numbers(self, code):
        return [float(value) for c, value in self.tags if c == code]

    def point(self, code = 10):
        return np.array([self.number(code), self.number(code + 10)])

    def normal_z(self):
        # +1 or -1 if the entity is drawn in the XY plane (seen from above or below), None for a tilted plane
        normal = np.array([self.number(210), self.number(220), self.number(230, 1.0)])
        z = normal[2] / max(np.linalg.norm(normal), 1e-12)
        return None if abs(z) < 0.9999 else np.sign(z)


class Transform:
    """Maps points to the drawing: matrix * point + offset."""
    def __init__(self, matrix, offset = (0.0, 0.0)):
        self.matrix = np.asarray(matrix, dtype=float)
        self.offset = np.asarray(offset, dtype=float)

    def point(self, p):
        return self.matrix.dot(p) + self.offset

    def then(self, outer):
        return Transform(outer.matrix.dot(self.matrix), outer.point(self.offset))

    def mirrored(self):
        return np.linalg.det(self.matrix) < 0

    def keeps_circles(self):
        # no different scales in X and Y
        a, b = self.matrix[:, 0], self.matrix[:, 1]
        scale = np.linalg.norm(a)
        return abs(np.dot(a, b)) < 1e-9 * scale ** 2 and abs(np.linalg.norm(b) - scale) < 1e-9 * scale


def read_tags(file_path):
    with open(file_path, "rb") as file:
        data = file.read()
    if data.startswith(b"AutoCAD Binary DXF"):
        raise DxfError(tr("This is a binary DXF, save it as ASCII DXF."))
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    tags = []
    try:
        for code, value in zip(lines[0::2], lines[1::2]):
            tags.append((int(code), value.strip()))
    except ValueError:
        raise DxfError(tr("This is not an ASCII DXF file."))
    if (0, "SECTION") not in tags:
        raise DxfError(tr("This is not a DXF file."))
    return tags


def spline_spans(entity):
    # (curve, u0, u1) for each knot span, curve(u) returns the point and the derivative
    degree = entity.flags(71)
    knots = np.array(entity.numbers(40))
    points = np.column_stack((entity.numbers(10), entity.numbers(20)))
    weights = np.array(entity.numbers(41) or [1.0] * len(points))
    if degree < 1 or len(points) <= degree or len(knots) != len(points) + degree + 1 or len(weights) != len(points):
        return [] # e.g. only fit points
    control = np.column_stack((points * weights[:, None], weights)) # homogeneous

    def de_boor(control, knots, degree, k, u):
        d = [control[k - degree + j] for j in range(degree + 1)]
        for r in range(1, degree + 1):
            for j in range(degree, r - 1, -1):
                low = knots[j + k - degree]
                alpha = (u - low) / (knots[j + 1 + k - r] - low)
                d[j] = (1 - alpha) * d[j - 1] + alpha * d[j]
        return d[degree]

    widths = knots[degree + 1:-1] - knots[1:-1 - degree]
    factors = np.where(widths > 0, degree / np.where(widths > 0, widths, 1), 0)
    slopes = (control[1:] - control[:-1]) * factors[:, None] # control points of the derivative

    def span(k):
        def curve(u):
            x, y, w = de_boor(control, knots, degree, k, u)
            dx, dy, dw = de_boor(slopes, knots[1:-1], degree - 1, k - 1, u)
            point = np.array([x, y]) / w
            return point, (np.array([dx, dy]) - dw * point) / w
        return curve

    return [(span(k), knots[k], knots[k + 1]) for k in range(degree, len(points)) if knots[k + 1] - knots[k] > 1e-12]


class Drawing:
    """
    Lines and arcs on layers, and how they are connected. Only show_layers() changes it, so copies (undo steps, the cycles
    of a drawing) share it: they use shown_with() instead.
    """
    def __init__(self, segments, segment_layers, layers, marks, heights = None, open_sides = (), part = None):
        self.part = part # the StepPart (Backend/stepDrawing.py) these contours are from, None for a drawing
        self.heights = heights or {} # of a part (StepDrawing): height of each layer, 0 is the top of the part
        self.open_sides = frozenset(open_sides) # segments where a floor of the part ends without a wall
        self.top = None # of a part: the height of its top in the turned file, see StepPart.drawing
        self.surfaces = None # segments around a flat floor that is seen from above, None: not known
        self.covered = frozenset() # segments of such a floor that lie (partly) under other material
        self.free = [] # the part of those floors that is seen from above: closed contours (height, Path, open per segment)
        self.segments = segments
        self.segment_layers = segment_layers # layer of each segment
        self.layers = layers # name: shown by default (not off or frozen), only layers with segments
        self._marks = marks # (layer, point, center) of the corners and the center points (center True)
        self.marks = [] # (point, center) of the shown layers
        self._node_points = []
        self._nodes = self._connect() # (node of the start, node of the end) of each segment
        self.shown = [] # indices of the segments that can be selected
        self._ends = {} # node: shown segments that start or end there
        self._variants = {} # shown layers: the drawing with them
        self.cache = {} # what others calculate from the shown segments (e.g. the lines of the views)
        self._data = self._key = None
        self.show_layers([name for name, shown in self.layers.items() if shown])

    def __deepcopy__(self, memo):
        return self

    def shown_with(self, layers):
        # the same drawing with only these layers shown
        layers = frozenset(layers)
        if layers not in self._variants:
            variant = copy.copy(self)
            variant.cache = {}
            variant.show_layers(layers)
            self._variants[layers] = variant
        return self._variants[layers]

    ############################### program file

    def to_data(self):
        # for a program file: the layers and all elements as one text, each one its layer (its index) and coordinates:
        # x y x y a line, x y x y x y 1 an arc (start, end, center, 1: counter-clockwise), x y 1 a mark (1: a center)
        if self._data is None:
            names = {name: index for index, name in enumerate(self.layers)}
            parts = []
            for segment, layer in zip(self.segments, self.segment_layers):
                points = [segment.start, segment.end] + ([segment.center] if segment.is_arc() else [])
                parts.append([names[layer], *points, *([int(segment.ccw)] if segment.is_arc() else [])])
            parts += [[names[layer], point, int(center)] for layer, point, center in self._marks if layer in names]
            self._data = {"layers": dict(self.layers), "elements": ";".join(
                " ".join(str(value) if isinstance(value, int) else " ".join(number(v, 5) for v in value) for value in part)
                for part in parts)}
            if self.heights:
                self._data["heights"] = [self.heights[name] for name in self.layers]
                self._data["open"] = sorted(self.open_sides)
            if self.part is not None:
                self._data["part"] = self.part.to_data()
            if self.top is not None:
                self._data["top"] = self.top
            if self.surfaces is not None:
                self._data["surfaces"] = sorted(self.surfaces)
            if self.covered:
                self._data["covered"] = sorted(self.covered)
                self._data["free"] = [[height, path.text(), [int(is_open) for is_open in opened]]
                                      for height, path, opened in self.free]
        return self._data

    @staticmethod
    def from_data(data):
        names = list(data["layers"])
        segments, segment_layers, marks = [], [], []
        for part in filter(None, data["elements"].split(";")):
            layer, *values = part.split()
            layer, values = names[int(layer)], [float(value) for value in values]
            points = np.array(values[:len(values) // 2 * 2]).reshape(-1, 2)
            if len(values) == 3:
                marks.append((layer, points[0], bool(values[-1])))
                continue
            if len(values) not in (4, 7):
                raise ValueError(part)
            segments.append(Segment(*points, ccw=bool(values[-1])) if len(values) == 7 else Segment(*points))
            segment_layers.append(layer)
        part = None
        if "part" in data:
            from Backend.stepDrawing import StepPart # imports this module
            part = StepPart.from_data(data["part"])
        heights = {name: float(height) for name, height in zip(names, data.get("heights", ()), strict=True)} \
            if "heights" in data else None
        drawing = Drawing(segments, segment_layers, {name: bool(shown) for name, shown in data["layers"].items()}, marks,
                          heights, [int(index) for index in data.get("open", ())], part)
        if "top" in data:
            drawing.top = float(data["top"])
        if "surfaces" in data:
            drawing.surfaces = frozenset(int(index) for index in data["surfaces"])
        if "covered" in data:
            drawing.covered = frozenset(int(index) for index in data["covered"])
            drawing.free = [(float(height), Path.parse(text), [bool(is_open) for is_open in opened])
                            for height, text, opened in data["free"]]
        return drawing

    def height(self, index):
        # of a segment below the top of the part, None in a flat drawing
        return self.heights.get(self.segment_layers[index])

    def key(self):
        # short text that differs for another drawing
        if self._key is None:
            data = self.to_data()
            text = repr(data["layers"]) + data["elements"]
            if self.heights:
                text += repr((data["heights"], data["open"]))
            if self.part is not None:
                text += self.part.key
            self._key = hashlib.sha1(text.encode("utf-8")).hexdigest()
        return self._key

    ############################### connections

    def _connect(self):
        # points in a grid, only the neighbor cells can hold a close one. The heights of a part aren't connected
        cells = {}

        def node(point, height):
            x, y = np.floor(point / JOIN_TOLERANCE).astype(int).tolist()
            for cell in ((i, j) for i in range(x - 1, x + 2) for j in range(y - 1, y + 2)):
                for index in cells.get((*cell, height), []):
                    if np.linalg.norm(self._node_points[index] - point) <= JOIN_TOLERANCE:
                        return index
            self._node_points.append(point)
            cells.setdefault((x, y, height), []).append(len(self._node_points) - 1)
            return len(self._node_points) - 1

        return [(node(segment.start, self.height(index)), node(segment.end, self.height(index)))
                for index, segment in enumerate(self.segments)]

    def show_layers(self, layers):
        # only the segments of these layers can be selected. The same segment drawn twice counts once
        marks = {}
        for layer, point, center in self._marks:
            if layer in layers:
                marks.setdefault((*np.round(point / JOIN_TOLERANCE).astype(int).tolist(), center), (point, center))
        self.marks = list(marks.values())
        self.shown = []
        self._ends = {}
        known = {} # nodes: middle points of the segments between them
        for index, segment in enumerate(self.segments):
            a, b = self._nodes[index]
            if self.segment_layers[index] not in layers or (a == b and segment.length() < 2 * JOIN_TOLERANCE):
                continue
            middle = middle_point(segment)
            # a circle has its start as its only node, its middle is the opposite point
            middles = known.setdefault((min(a, b), max(a, b)), [])
            if any(np.linalg.norm(middle - other) <= JOIN_TOLERANCE for other in middles):
                continue
            middles.append(middle)
            self.shown.append(index)
            for node in (a, b):
                self._ends.setdefault(node, []).append(index)

    def bounds(self):
        if not self.segments:
            return np.zeros(2), np.zeros(2) # a part without contours in this orientation
        points = np.vstack([self.segments[index].points() for index in (self.shown or range(len(self.segments)))])
        return points.min(axis=0), points.max(axis=0)

    def contour(self, index):
        # the segments connected to this one, in both directions up to an open end or a branch
        found = {index}
        for node in self._nodes[index]:
            current = index
            while len(self._ends[node]) == 2:
                current = next((i for i in self._ends[node] if i != current), current)
                if current in found:
                    break
                found.add(current)
                a, b = self._nodes[current]
                node = b if node == a else a
        return found

    def chains(self, selected):
        # the selected segments in groups that are connected to each other
        ends, groups, left = {}, [], set(selected)
        for index in left:
            for node in self._nodes[index]:
                ends.setdefault(node, []).append(index)
        while left:
            group, waiting = set(), [min(left)]
            while waiting:
                index = waiting.pop()
                if index not in group:
                    group.add(index)
                    waiting += [i for node in self._nodes[index] for i in ends[node]]
            groups.append(group)
            left -= group
        return groups

    def loops(self):
        # the closed contours of the shown segments: [(their indices, Path)]
        if "loops" not in self.cache:
            loops = []
            for group in self.chains(self.shown):
                try:
                    path = self.path(group, min(group))
                except PathError:
                    continue # it branches
                if path.closed():
                    loops.append((group, path))
            self.cache["loops"] = loops
        return self.cache["loops"]

    def pieces(self):
        # the shown segments as straight pieces: starts (n, 2), ends (n, 2) and the index of the segment of each one
        if "pieces" not in self.cache:
            lines = [self.segments[index].points() for index in self.shown]
            starts = [line[:-1] for line in lines] or [np.zeros((0, 2))]
            ends = [line[1:] for line in lines] or [np.zeros((0, 2))]
            self.cache["pieces"] = (np.vstack(starts), np.vstack(ends),
                                    np.repeat(np.array(self.shown, dtype=int), [len(line) - 1 for line in lines]))
        return self.cache["pieces"]

    def piece_heights(self):
        # the height of each of the pieces(), 0 in a flat drawing
        if "piece_heights" not in self.cache:
            heights = np.array([self.height(index) or 0.0 for index in range(len(self.segments))])
            self.cache["piece_heights"] = heights[self.pieces()[2]]
        return self.cache["piece_heights"]

    def path(self, selected, first, reverse = False, turn = 0):
        """
        The selected segments as one Path in mm. It runs in the direction of the segment first, a closed path also
        starts there. turn: moves the start of a closed path on by so many segments. reverse: the other direction.
        """
        ends = {}
        for index in selected:
            for node in self._nodes[index]:
                ends.setdefault(node, []).append(index)
        if any(len(indices) > 2 for indices in ends.values()):
            raise PathError(tr("The selected elements branch, a path has to be a single line. "
                               "Ctrl + click removes an element."))

        def walk(index, node):
            # [(segment, forward)] from the segment that starts at node to the end of the line
            chain, visited = [], set()
            while True:
                forward = self._nodes[index][0] == node
                chain.append((index, forward))
                visited.add(index)
                node = self._nodes[index][1 if forward else 0]
                following = [i for i in ends[node] if i not in visited]
                if not following:
                    return chain, node
                index = following[0]

        start, end = self._nodes[first]
        chain, last_node = walk(first, start)
        closed = last_node == start
        if not closed: # the part before the first segment
            back, _ = walk(first, end)
            chain = [(i, not forward) for i, forward in reversed(back)] + chain[1:]
        if len(chain) != len(selected):
            raise PathError(tr("The selected elements aren't connected to each other. Ctrl + click adds the missing "
                               "ones or removes an element."))
        path = Path([self._joined(index, forward) for index, forward in chain])
        if closed:
            path = turned(path, turn)
        return path.reversed() if reverse else path

    def _joined(self, index, forward):
        # the segment with its ends exactly at the nodes
        segment = self.segments[index]
        a, b = (self._node_points[node] for node in self._nodes[index])
        center = segment.center
        if segment.is_arc():
            chord = b - a
            if np.linalg.norm(chord) > JOIN_TOLERANCE:
                along = unit(chord)
                center = center + along * np.dot((a + b) / 2 - center, along) # same distance to both ends
            else:
                center = center + (a - segment.start)
        joined = Segment(a, b, center, segment.ccw)
        return joined if forward else joined.reversed()

class DxfDrawing(Drawing):
    """The drawing of a DXF file."""
    def __init__(self, file_path):
        self.segments = []
        self.segment_layers = []
        self._marks = []
        self._entity_marks = [] # (point, center) of the entity that is read
        self.layers = {}
        self.ignored = {} # kind of entity that can't be milled: count
        self.unit = tr("no unit, read as mm")
        self._blocks = {} # name: BLOCK entity
        self._layer_states = {} # name: shown
        try:
            self._read(read_tags(file_path))
        except DxfError:
            raise
        except (ValueError, IndexError) as error:
            raise DxfError(tr("The file is damaged ({error}).").format(error=error))
        if not self.segments:
            raise DxfError(tr("The file has no lines, arcs, polylines, ellipses or splines in the XY plane."))
        super().__init__(self.segments, self.segment_layers, self.layers, self._marks)

    ############################### reading

    def _read(self, tags):
        scale = 1.0
        for (code, value), (_, following) in zip(tags, tags[1:]):
            if code == 9 and value == "$INSUNITS" and int(following) in UNITS:
                self.unit, scale = UNITS[int(following)]
        section = block = polyline = current = None
        started = False # the tag after 0 SECTION holds the name of the section
        entities, blocks, layers = [], [], []
        for code, value in tags:
            if code == 0:
                current, started = None, False
                if value in ("SECTION", "ENDSEC"):
                    section, started = None, value == "SECTION"
                elif section in ("TABLES", "BLOCKS", "ENTITIES"):
                    current = Entity(value)
                    if value == "BLOCK":
                        block = current
                        blocks.append(block)
                    elif value == "ENDBLK":
                        block = None
                    elif value == "VERTEX" and polyline is not None:
                        polyline.vertices.append(current)
                    elif value not in ("SEQEND", "ATTRIB"):
                        polyline = current if value == "POLYLINE" else None
                        if section == "BLOCKS" and block is not None:
                            block.content.append(current)
                        elif section == "ENTITIES":
                            entities.append(current)
                        elif section == "TABLES" and value == "LAYER":
                            layers.append(current)
            elif started and code == 2:
                section, started = value, False
            elif current is not None:
                current.tags.append((code, value))
        self._blocks = {block.text(2).lower(): block for block in blocks}
        # a negative color is a layer that is off, flag 1 a frozen one
        self._layer_states = {layer.text(2).lower(): layer.number(62, 7) >= 0 and not layer.flags() & 1
                              for layer in layers}
        for entity in entities:
            self._add(entity, Transform(np.eye(2) * scale), None, 0)

    def _ignore(self, kind):
        self.ignored[kind] = self.ignored.get(kind, 0) + 1

    def _add(self, entity, transform, block_layer, depth):
        kind = entity.kind
        self._entity_marks = []
        if entity.flags(67) or entity.flags(60):
            return # paper space, invisible
        layer = entity.text(8, "0")
        if layer == "0" and block_layer is not None:
            layer = block_layer # layer 0 in a block is the layer of the insert
        if kind in ("ARC", "CIRCLE", "LWPOLYLINE", "INSERT") or (kind == "POLYLINE" and not entity.flags() & 8):
            # these are stored in the coordinates of their own plane, seen from below X is mirrored
            normal = entity.normal_z()
            if normal is None:
                return self._ignore(tr("{kind} in a tilted plane").format(kind=kind))
            if normal < 0:
                transform = Transform(np.diag([-1.0, 1.0])).then(transform)
        if kind == "INSERT":
            return self._add_insert(entity, transform, layer, depth)
        if kind == "LINE":
            segments = self._line(entity.point(10), entity.point(11), transform)
        elif kind in ("ARC", "CIRCLE"):
            segments = self._arc(entity, transform)
        elif kind == "LWPOLYLINE":
            segments = self._polyline(self._light_vertices(entity), entity.flags() & 1, transform)
        elif kind == "POLYLINE" and not entity.flags() & (16 | 64): # not a mesh
            vertices = [(v.point(), v.number(42)) for v in entity.vertices if not v.flags() & 16] # no spline frame
            segments = self._polyline(vertices, entity.flags() & 1, transform)
        elif kind == "ELLIPSE":
            if entity.normal_z() is None:
                return self._ignore(tr("{kind} in a tilted plane").format(kind="ELLIPSE"))
            segments = self._ellipse(entity, transform)
        elif kind == "SPLINE":
            spans = spline_spans(entity)
            if not spans:
                return self._ignore(tr("SPLINE without control points"))
            segments = [s for curve, u0, u1 in spans for s in self._fit(curve, u0, u1, transform)]
            if segments and np.linalg.norm(segments[-1].end - segments[0].start) > JOIN_TOLERANCE:
                self._mark_ends(segments[0].start, segments[-1].end)
        else:
            return self._ignore(kind)
        self._marks += [(layer, point, center) for point, center in self._entity_marks]
        for segment in segments:
            if segment.length() >= MIN_LENGTH:
                self.segments.append(segment)
                self.segment_layers.append(layer)
                self.layers.setdefault(layer, self._layer_states.get(layer.lower(), True))

    def _add_insert(self, entity, transform, layer, depth):
        block = self._blocks.get(entity.text(2).lower())
        if block is None or depth >= MAX_BLOCK_DEPTH:
            return self._ignore(tr("INSERT without its block"))
        angle = np.deg2rad(entity.number(50))
        turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        matrix = turn.dot(np.diag([entity.number(41, 1.0), entity.number(42, 1.0)]))
        for column in range(max(int(entity.number(70, 1)), 1)):
            for row in range(max(int(entity.number(71, 1)), 1)):
                spacing = turn.dot([column * entity.number(44), row * entity.number(45)])
                inner = Transform(matrix, entity.point() + spacing - matrix.dot(block.point())).then(transform)
                for content in block.content:
                    self._add(content, inner, layer, depth + 1)

    def _mark_ends(self, start, end):
        self._entity_marks += [(start, False), (end, False)]

    def _line(self, start, end, transform):
        start, end = transform.point(start), transform.point(end)
        self._mark_ends(start, end)
        return [Segment(start, end)]

    def _fit(self, curve, u0, u1, transform):
        def transformed(u):
            point, derivative = curve(u)
            return transform.point(point), transform.matrix.dot(derivative)
        return fit(transformed, u0, u1)

    def _fit_round(self, center, axis_x, axis_y, start, sweep, transform):
        # circle or ellipse arc, in quarters so that a symmetric curve isn't mistaken for a straight one
        def curve(u):
            return center + np.cos(u) * axis_x + np.sin(u) * axis_y, np.cos(u) * axis_y - np.sin(u) * axis_x
        self._entity_marks.append((transform.point(center), True))
        if abs(sweep) < 2 * np.pi - EPS:
            self._mark_ends(*(transform.point(curve(u)[0]) for u in (start, start + sweep)))
        steps = np.linspace(start, start + sweep, 5)
        return [s for u0, u1 in zip(steps, steps[1:]) for s in self._fit(curve, u0, u1, transform)]

    def _arc_segments(self, start, end, center, sweep, transform):
        # arc by its signed sweep (positive counter-clockwise)
        if transform.keeps_circles():
            segment = Segment(transform.point(start), transform.point(end), transform.point(center),
                              (sweep > 0) != transform.mirrored())
            self._entity_marks.append((segment.center, True))
            if not segment.full_circle():
                self._mark_ends(segment.start, segment.end)
            return [segment]
        radial = start - center # a block with different scales turns it into an ellipse
        return self._fit_round(center, radial, left_normal(radial), 0, sweep, transform)

    def _arc(self, entity, transform):
        center, radius = entity.point(), entity.number(40)
        if radius <= 0:
            return []
        start, end = (0.0, 360.0) if entity.kind == "CIRCLE" else (entity.number(50), entity.number(51))
        sweep = (end - start) % 360 or 360.0
        first, last = (center + radius * np.array([np.cos(a), np.sin(a)]) for a in np.deg2rad([start, start + sweep]))
        if sweep == 360:
            last = first.copy()
        return self._arc_segments(first, last, center, np.deg2rad(sweep), transform)

    def _light_vertices(self, entity):
        vertices = [] # [point, bulge]
        for code, value in entity.tags:
            if code == 10:
                vertices.append([np.array([float(value), 0.0]), 0.0])
            elif vertices and code == 20:
                vertices[-1][0][1] = float(value)
            elif vertices and code == 42:
                vertices[-1][1] = float(value)
        return vertices

    def _polyline(self, vertices, closed, transform):
        pairs = list(zip(vertices, vertices[1:]))
        if closed and vertices:
            pairs.append((vertices[-1], vertices[0]))
        segments = []
        for (start, bulge), (end, _) in pairs:
            chord = end - start
            if np.linalg.norm(chord) < 1e-9:
                continue
            if abs(bulge) < 1e-9:
                segments += self._line(start, end, transform)
            else: # bulge: tangent of a quarter of the sweep
                center = (start + end) / 2 + left_normal(chord) * (1 - bulge ** 2) / (4 * bulge)
                segments += self._arc_segments(start, end, center, 4 * np.arctan(bulge), transform)
        return segments

    def _ellipse(self, entity, transform):
        major = entity.point(11)
        minor = entity.normal_z() * entity.number(40, 1.0) * left_normal(major)
        start = entity.number(41)
        sweep = (entity.number(42, 2 * np.pi) - start) % (2 * np.pi)
        if sweep < 1e-6 or sweep > 2 * np.pi - 1e-6:
            sweep = 2 * np.pi
        return self._fit_round(entity.point(), major, minor, start, sweep, transform)


def middle_point(segment):
    if not segment.is_arc():
        return (segment.start + segment.end) / 2
    angle = segment.sweep() / 2 * (1 if segment.ccw else -1)
    c, s = np.cos(angle), np.sin(angle)
    return segment.center + np.array([[c, -s], [s, c]]).dot(segment.start - segment.center)


def turned(path, turn):
    # a closed path that starts turn segments later, a circle so many quarters later
    if len(path.segments) > 1:
        turn %= len(path.segments)
        return Path(path.segments[turn:] + path.segments[:turn])
    segment = path.segments[0]
    radial = segment.start - segment.center
    for _ in range(turn % 4):
        radial = left_normal(radial)
    return Path([Segment(segment.center + radial, segment.center + radial, segment.center, segment.ccw)])
