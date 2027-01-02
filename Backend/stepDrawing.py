import base64
import hashlib
import io
import os
import zlib

import numpy as np

from Backend.arcFit import fit
from Backend.dxfDrawing import Drawing, DxfDrawing, DxfError
from Backend.i18n import tr
from Backend.profilePath import Segment


# Reads the contours of a finished part from a STEP file, for milling it from above (along Z, the part can be turned): the edges
# around its flat floors and along the foot of its vertical walls, one layer per height. OpenCASCADE (OCP) reads the file
# and is only imported here, when a STEP file is loaded.

EXTENSIONS = (".step", ".stp")
LEVEL = 1e-3 # mm: an edge is horizontal and two heights are the same within this
VERTICAL = 1e-3 # largest Z of the normal of a vertical wall
BESIDE = 0.01 # mm from an edge to the points that are checked for material above them
MAX_TURNED = 16 # orientations of a part that are kept
# of the triangles that show the part: how far they can be from it, as a part of its size and at least in mm, and the
# largest angle between two of them in rad
MESH_DEVIATION, MIN_DEVIATION, MESH_ANGLE = 1 / 4000, 0.01, 0.3
EDGE_PIECES = 24 # straight pieces that show a curved edge


def read_drawing(file_path):
    # the Drawing of a DXF or STEP file, raises DxfError or OSError
    if os.path.splitext(file_path)[1].lower() in EXTENSIONS:
        return StepPart.from_file(file_path).drawing()
    return DxfDrawing(file_path)


class StepPart:
    """
    The part of a STEP file, as the compressed file. It never changes, all copies of a drawing share it. It is only read
    when it gets turned: a program file also holds the contours of the last orientation.
    """
    def __init__(self, packed):
        self.packed = packed
        self.key = hashlib.sha1(packed).hexdigest()
        self._shape = None
        self._data = None
        self._drawings = {} # (angle around X, around Y): StepDrawing
        self._mesh = None

    @staticmethod
    def from_file(file_path):
        with open(file_path, "rb") as file:
            content = file.read()
        if b"ISO-10303-21" not in content[:1000]:
            raise DxfError(tr("This is not a STEP file."))
        part = StepPart(zlib.compress(content, 9))
        part.shape() # raises DxfError
        return part

    def to_data(self):
        if self._data is None:
            self._data = base64.b64encode(self.packed).decode("ascii")
        return self._data

    @staticmethod
    def from_data(data):
        return StepPart(base64.b64decode(data))

    def shape(self):
        # the OpenCASCADE shape as it is in the file
        if self._shape is None:
            self._shape = self._read()
        return self._shape

    def drawing(self, angle_x = 0.0, angle_y = 0.0):
        # the contours seen from above after turning the part around X, then around Y (degrees, the axes stand still)
        angles = (angle_x % 360, angle_y % 360)
        if angles not in self._drawings:
            drawing = StepDrawing(self, self._turned(*angles))
            while len(self._drawings) >= MAX_TURNED:
                del self._drawings[next(iter(self._drawings))]
            self._drawings[angles] = drawing
        return self._drawings[angles]

    def mesh(self):
        # the solid as it is in the file, to show it: corners of its triangles (n, 3, 3), ends of its edges (m, 2, 3),
        # and per triangle whether it is flat, and the axis (n, 3) of a round one (nan: another surface)
        if self._mesh is None:
            self._mesh = self._make_mesh(self.shape())
        return self._mesh

    @staticmethod
    def _make_mesh(shape):
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
        from OCP.BRepBndLib import BRepBndLib
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.Bnd import Bnd_Box
        from OCP.GeomAbs import GeomAbs_CurveType, GeomAbs_SurfaceType
        from OCP.TopAbs import TopAbs_Orientation, TopAbs_ShapeEnum
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopLoc import TopLoc_Location
        from OCP.TopoDS import TopoDS
        box = Bnd_Box()
        BRepBndLib.Add_s(shape, box, False)
        size = box.CornerMin().Distance(box.CornerMax())
        BRepMesh_IncrementalMesh(shape, max(size * MESH_DEVIATION, MIN_DEVIATION), False, MESH_ANGLE, True)
        triangles, edges, known = [np.zeros((0, 3, 3))], [np.zeros((0, 2, 3))], {}
        flat, axes = [np.zeros(0, dtype=bool)], [np.zeros((0, 3))]
        explorer = TopExp_Explorer(shape, TopAbs_ShapeEnum.TopAbs_FACE)
        while explorer.More():
            face = TopoDS.Face(explorer.Current())
            explorer.Next()
            place = TopLoc_Location()
            mesh = BRep_Tool.Triangulation_s(face, place)
            if mesh is None:
                continue
            move = place.Transformation()
            nodes = [mesh.Node(i).Transformed(move) for i in range(1, mesh.NbNodes() + 1)]
            nodes = np.array([(node.X(), node.Y(), node.Z()) for node in nodes])
            corners = np.array([[mesh.Triangle(i).Value(k) for k in (1, 2, 3)] for i in range(1, mesh.NbTriangles() + 1)]) - 1
            if face.Orientation() == TopAbs_Orientation.TopAbs_REVERSED:
                corners = corners[:, ::-1]
            triangles.append(nodes[corners])
            surface = BRepAdaptor_Surface(face)
            kind, axis = surface.GetType(), (np.nan,) * 3
            if kind in (GeomAbs_SurfaceType.GeomAbs_Cylinder, GeomAbs_SurfaceType.GeomAbs_Cone):
                shape_of = surface.Cylinder() if kind == GeomAbs_SurfaceType.GeomAbs_Cylinder else surface.Cone()
                direction = shape_of.Axis().Direction()
                axis = direction.X(), direction.Y(), direction.Z()
            flat.append(np.full(len(corners), kind == GeomAbs_SurfaceType.GeomAbs_Plane))
            axes.append(np.tile(np.array(axis, dtype=float), (len(corners), 1)))
        explorer = TopExp_Explorer(shape, TopAbs_ShapeEnum.TopAbs_EDGE)
        while explorer.More():
            edge = TopoDS.Edge(explorer.Current())
            explorer.Next()
            same = known.setdefault(hash(edge), [])
            if BRep_Tool.Degenerated_s(edge) or any(other.IsSame(edge) for other in same):
                continue
            same.append(edge)
            curve = BRepAdaptor_Curve(edge)
            pieces = 1 if curve.GetType() == GeomAbs_CurveType.GeomAbs_Line else EDGE_PIECES
            points = [curve.Value(u) for u in np.linspace(curve.FirstParameter(), curve.LastParameter(), pieces + 1)]
            points = np.array([(point.X(), point.Y(), point.Z()) for point in points])
            edges.append(np.stack((points[:-1], points[1:]), axis=1))
        return np.vstack(triangles), np.vstack(edges), np.concatenate(flat), np.vstack(axes)

    def _turned(self, angle_x, angle_y):
        shape = self.shape()
        from OCP.TopLoc import TopLoc_Location
        from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
        for axis, angle in (((1, 0, 0), angle_x), ((0, 1, 0), angle_y)):
            if angle:
                turn = gp_Trsf()
                turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*axis)), np.deg2rad(angle))
                shape = shape.Moved(TopLoc_Location(turn))
        return shape

    def _read(self):
        try:
            from OCP.IFSelect import IFSelect_ReturnStatus
            from OCP.STEPControl import STEPControl_Reader
        except ImportError:
            raise DxfError(tr("STEP files need the Python package cadquery-ocp-novtk (see requirements.txt)."))
        reader = STEPControl_Reader()
        try:
            content = io.BytesIO(zlib.decompress(self.packed))
            if reader.ReadStream("part.step", content) != IFSelect_ReturnStatus.IFSelect_RetDone:
                raise DxfError(tr("The STEP file is damaged."))
            reader.TransferRoots()
            shape = reader.OneShape()
        except (RuntimeError, zlib.error) as error: # the errors of OpenCASCADE
            raise DxfError(tr("The file is damaged ({error}).").format(error=error))
        if shape is None or shape.IsNull():
            raise DxfError(tr("The STEP file holds no part."))
        return shape


class StepDrawing(Drawing):
    """The contours of a StepPart in one orientation, none if nothing of it can be milled from above. The heights are
    measured from the top of the part."""
    def __init__(self, part, shape):
        self.unit = "mm" # OpenCASCADE converts the unit of the file
        self.ignored = {}
        found, surface_height, top = self._find_edges(shape) # [(height, segments, open, center)]
        names, segments, segment_layers, marks, open_sides = {}, [], [], [], []
        for height in sorted({entry[0] for entry in found}, reverse=True):
            names[height] = f"Z {height:g}"
        for height, pieces, is_open, center in found:
            layer = names[height]
            if is_open:
                open_sides += range(len(segments), len(segments) + len(pieces))
            segments += pieces
            segment_layers += [layer] * len(pieces)
            if center is not None:
                marks.append((layer, center, True))
            if not pieces[0].full_circle():
                marks += [(layer, pieces[0].start, False), (layer, pieces[-1].end, False)]
        super().__init__(segments, segment_layers, {name: True for name in names.values()}, marks,
                         {name: height for height, name in names.items()}, open_sides, part)
        self.top = top
        # around a surface the part is as high as the contour on its inside, not in a hole or under the top of a stud
        surfaces = set()
        for group, path in self.loops():
            height = self.height(min(group))
            checks = [surface_height(*point) for point in points_inside(path)]
            if sum(z is not None and abs(z - height) < 2 * LEVEL for z in checks) > len(checks) / 2:
                surfaces |= group
        self.surfaces = frozenset(surfaces)

    @staticmethod
    def _find_edges(shape):
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
        from OCP.BRepBndLib import BRepBndLib
        from OCP.Bnd import Bnd_Box
        from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
        from OCP.TopAbs import TopAbs_ShapeEnum, TopAbs_Orientation
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS
        from OCP.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Vec

        def heights(part):
            box = Bnd_Box()
            BRepBndLib.AddOptimal_s(part, box, False, False)
            low, high = box.CornerMin(), box.CornerMax()
            return low.Z(), high.Z()

        def explore(part, kind, cast):
            explorer = TopExp_Explorer(part, kind)
            while explorer.More():
                yield cast(explorer.Current())
                explorer.Next()

        def normals(face):
            # unit normals at a few points, out of the material
            surface = BRepAdaptor_Surface(face, True)
            sign = -1 if face.Orientation() == TopAbs_Orientation.TopAbs_REVERSED else 1
            found = []
            for s in (0.12, 0.5, 0.88):
                for t in (0.12, 0.5, 0.88):
                    u = surface.FirstUParameter() * (1 - s) + surface.LastUParameter() * s
                    v = surface.FirstVParameter() * (1 - t) + surface.LastVParameter() * t
                    point, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
                    surface.D1(u, v, point, du, dv)
                    normal = du.Crossed(dv)
                    if normal.Magnitude() > 1e-12:
                        found.append(sign * np.array([normal.X(), normal.Y(), normal.Z()]) / normal.Magnitude())
            return np.array(found).reshape(-1, 3)

        top = heights(shape)[1]
        above = IntCurvesFace_ShapeIntersector()
        above.Load(shape, 1e-6)

        def free_above(x, y, z):
            above.Perform(gp_Lin(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), 0.0, max(top - z, 0) + 1.0)
            return above.NbPnt() == 0

        bottom = heights(shape)[0]

        def surface_height(x, y):
            # how high the part is there below its top, None beside it
            above.Perform(gp_Lin(gp_Pnt(x, y, bottom - 1), gp_Dir(0, 0, 1)), 0.0, top - bottom + 2)
            hits = [above.WParameter(i) for i in range(1, above.NbPnt() + 1)]
            return max(hits) + bottom - 1 - top if hits else None

        faces = list(explore(shape, TopAbs_ShapeEnum.TopAbs_FACE, TopoDS.Face))
        ranges = [heights(face) for face in faces]
        edges = {} # edge: the faces beside it. TShape and place make it the same edge in both faces
        for number, face in enumerate(faces):
            for edge in explore(face, TopAbs_ShapeEnum.TopAbs_EDGE, TopoDS.Edge):
                group = edges.setdefault(hash(edge), [])
                entry = next((entry for entry in group if entry[0].IsSame(edge)), None)
                if entry is None:
                    entry = (edge, [])
                    group.append(entry)
                entry[1].append(number)
        floors, walls = set(), set()
        for number, face in enumerate(faces):
            z = normals(face)[:, 2]
            low, high = ranges[number]
            if len(z) and np.all(z > 0.999) and high - low < LEVEL:
                floors.add(number)
            elif len(z) and np.all(np.abs(z) < VERTICAL):
                walls.add(number)

        found = []
        for edge, beside in (entry for group in edges.values() for entry in group):
            if BRep_Tool.Degenerated_s(edge):
                continue
            curve = BRepAdaptor_Curve(edge)
            first, last = curve.FirstParameter(), curve.LastParameter()
            samples = [curve.Value(u) for u in np.linspace(first, last, 9)]
            z = samples[0].Z()
            if any(abs(point.Z() - z) > LEVEL for point in samples):
                continue
            floor = any(number in floors for number in beside)
            if len(beside) > 1 and all(number in floors for number in beside):
                continue # inside a floor of several faces
            if not floor and not any(number in walls and abs(ranges[number][0] - z) < LEVEL for number in beside):
                continue
            # the tool gets there if nothing is above one of its sides
            point, along = gp_Pnt(), gp_Vec()
            curve.D1(first * 0.47 + last * 0.53, point, along)
            side = np.array([-along.Y(), along.X()])
            length = np.linalg.norm(side)
            if length < 1e-12:
                continue
            side *= BESIDE / length
            free = [free_above(point.X() + s * side[0], point.Y() + s * side[1], z + 2 * LEVEL) for s in (1, -1)]
            if not any(free):
                continue
            pieces, center = segments_of(curve, first, last)
            if pieces:
                # open: a floor ends there without a wall (or a fillet, a slope) that goes up
                rises = any(ranges[number][0] > z - LEVEL and ranges[number][1] > z + LEVEL for number in beside)
                is_open = floor and all(free) and not rises
                found.append((round(z - top, 3) + 0.0, pieces, is_open, center))
        return found, surface_height, top


def points_inside(path, count = 7):
    # points just inside a closed path, beside some of its pieces
    points = path.points()
    steps = np.diff(points, axis=0)
    long = np.flatnonzero(np.linalg.norm(steps, axis=1) > 1e-6)
    long = long[np.linspace(0, len(long) - 1, min(count, len(long))).astype(int)]
    inwards = np.column_stack((-steps[long, 1], steps[long, 0])) / np.linalg.norm(steps[long], axis=1)[:, None]
    return (points[long] + steps[long] / 2 + inwards * BESIDE * 2 * np.sign(path.signed_area())).tolist()


def segments_of(curve, first, last):
    # (the Segments of a horizontal edge, the center of a circle or None)
    from OCP.GeomAbs import GeomAbs_CurveType
    from OCP.gp import gp_Pnt, gp_Vec

    def at(u):
        point, derivative = gp_Pnt(), gp_Vec()
        curve.D1(u, point, derivative)
        return np.array([point.X(), point.Y()]), np.array([derivative.X(), derivative.Y()])

    start, end = at(first)[0], at(last)[0]
    kind = curve.GetType()
    if kind == GeomAbs_CurveType.GeomAbs_Line:
        return ([Segment(start, end)] if np.linalg.norm(end - start) > LEVEL else []), None
    if kind == GeomAbs_CurveType.GeomAbs_Circle:
        circle = curve.Circle()
        center = np.array([circle.Location().X(), circle.Location().Y()])
        if last - first > 2 * np.pi - 1e-6:
            end = start.copy()
        return [Segment(start, end, center, circle.Axis().Direction().Z() > 0)], center
    if kind == GeomAbs_CurveType.GeomAbs_BSplineCurve:
        spline = curve.BSpline() # it can have corners at its knots
        knots = [spline.Knot(index) for index in range(1, spline.NbKnots() + 1)]
        steps = [first, *(knot for knot in knots if first + 1e-9 < knot < last - 1e-9), last]
    else:
        steps = np.linspace(first, last, 5) # in quarters, so a symmetric curve isn't mistaken for a straight one
    return [segment for u0, u1 in zip(steps, steps[1:]) for segment in fit(at, u0, u1)], None
