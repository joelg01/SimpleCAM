import os

import numpy as np
from PySide6.QtGui import QPainterPath
from PySide6.QtCore import Qt

from Backend import cycleIcon, sketch
from Backend.cycle import Cycle, CycleError
from Backend.dxfDrawing import Drawing, DxfError
from Backend.i18n import tr
from Backend.rotaryFrame import rotation_x, rotation_y, rotation_z
from Backend.stepDrawing import read_drawing


LAYER = "LAYER:" # start of the parameter keys of the layers, 1 or 0: shown or not
TURNS = ("ROTATION_X", "ROTATION_Y") # parameters only a STEP part has, its contours change with them
FAR = 2000 # mm: a drawing further from its own zero is placed by its lower left corner instead
MAX_SNAP_POINTS = 3000 # they are searched on every move of the mouse


class CycleDxfDrawing(Cycle):
    """
    A DXF drawing or the contours of a STEP part in the program: shown where it lies on the part, also on a turned one, mills nothing. Cycles are made
    from its contours (Backend/contours.py), they copy the geometry and don't change with the drawing.
    The elements are saved in the program file (Drawing.to_data), so the file isn't needed any more.
    The contours of a part lie at their heights below Z, the top of the part (Drawing.height).
    """
    name = tr("Import Geometry")
    code = "DXF_Drawing"
    color = (40, 40, 40)
    other = True
    reference = True
    file_types = tr("Drawings and Parts (*.dxf *.step *.stp);;All Files (*)")
    _default_params = {
        "X": [tr("X Position"), 0.0],
        "Y": [tr("Y Position"), 0.0],
        "Z": [tr("Z Position"), 0.0],
        "ORIGIN": [tr("Reference Point"), "ZERO"],
        "ROTATION": [tr("Rotation Angle"), 0.0],
        "SCALE": [tr("Scale"), 1.0],
    }
    _points = [("X", "Y")]
    choice_params = {"ORIGIN": [(tr("Its Zero"), "ZERO"), (tr("Lower Left"), "LOW"), (tr("Center"), "CENTER")]}
    description = tr('Shows a DXF drawing or the contours of a STEP part and mills nothing. **Drag one of its lines to move it.** **Click a contour in the view** (Ctrl + click '
                     'adds more) and choose above the view what to mill there: the new cycle gets **a copy of the contour** '
                     'that you can change, moving the drawing later doesn\'t move it. **After Rotate Axes the drawing lies '
                     'in the tilted plane.**')
    _hints = {
        'X': tr('X Position: where the Reference Point of the drawing lies. Dragging the drawing in the view moves it too.'),
        'Y': tr('Y Position: where the Reference Point of the drawing lies. Dragging the drawing in the view moves it too.'),
        'Z': tr('Z Position: height of the plane the drawing lies in. **New cycles start there**: it is the top of their '
                'material, so usually the surface to mill. **For a STEP part it is the top of the part**, its '
                'contours lie below it and new cycles get their depth from them.'),
        'ORIGIN': tr('Reference Point: the point of the drawing that lies at X and Y, and that it turns and scales around.'),
        'ROTATION': tr('Rotation Angle: turns the drawing counterclockwise around its Reference Point, in degrees.'),
        'ROTATION_X': tr('Rotation around X: turns the part around the X axis, in degrees (right hand rule). **The side that '
                         'is up then gets milled**, its contours are found again. X is turned first, then Y, then Z. '
                         '180 turns it upside down. With the Reference Point Lower Left it stays at its place.'),
        'ROTATION_Y': tr('Rotation around Y: turns the part around the Y axis, in degrees (right hand rule), after the '
                         'rotation around X. **The side that is up then gets milled**, its contours are found again.'),
        'SCALE': tr('Scale: multiplies the size of the drawing, 1 keeps it. The unit of the file is already converted to '
                    'mm.'),
    }

    def __init__(self, gcode = ""):
        super().__init__(gcode)
        self.drawing = None # Backend/dxfDrawing.py, shared by all copies
        self.file_name = ""
        self.turn_error = "" # why the part couldn't be turned, the contours are those of before

    ############################### the drawing

    @classmethod
    def from_file(cls, file_path):
        # raises DxfError or OSError
        cycle = cls()
        cycle.load_file(file_path)
        return cycle

    def load_file(self, file_path):
        # also instead of the drawing it has, that keeps the position and which layers are shown
        drawing = read_drawing(file_path)
        if drawing.part is not None and any(key in self.params for key in TURNS):
            drawing = drawing.part.drawing(*self.part_turns())
        self.set_drawing(drawing, os.path.basename(file_path))
        self.description = type(self).description + "\n" + tr("Loaded {file} ({unit}).").format(
            file=self.file_name, unit=drawing.unit)
        if drawing.part is not None:
            self.description += " " + tr("**The part is milled from above, turn the side to mill up with the rotations around X and Y.** Its layers are the heights of "
                                         "the floors and lower wall edges, measured from its top. "
                                         "The 3D view shows the whole part while it is selected.")
        if drawing.ignored:
            self.description += " " + tr("Not read: ") + ", ".join(
                f"{count} x {kind}" for kind, count in drawing.ignored.items())
        if self.params["ORIGIN"][1] == "ZERO" and np.abs(self.bounds()).max() > FAR:
            self.params["ORIGIN"][1] = "LOW"
            self.description += "\n" + tr("The drawing is far from its zero, so its lower left corner is the Reference Point.")

    def set_drawing(self, drawing, file_name):
        old = {key: value[1] for key, value in self.params.items() if key.startswith(LAYER)}
        for key in old:
            del self.params[key]
        self.drawing, self.file_name = drawing, file_name
        if drawing.part is not None:
            turns = {key: self.params.pop(key, [label, 0.0]) for key, label in
                     zip(TURNS, (tr("Rotation around X"), tr("Rotation around Y")))}
            self.params["ROTATION"][0] = tr("Rotation around Z")
            params = {} # the same object stays, the three rotations together
            for key, value in self.params.items():
                params.update(turns if key == "ROTATION" else {})
                params[key] = value
            self.params.clear()
            self.params.update(params)
        else:
            for key in TURNS:
                self.params.pop(key, None)
            self.params["ROTATION"][0] = self._default_params["ROTATION"][0]
        for name, shown in drawing.layers.items():
            self.params[LAYER + name] = [tr("Layer {name}").format(name=name), old.get(LAYER + name, int(shown))]
        self.bool_params = [key for key in self.params if key.startswith(LAYER)]
        self.name = f"{CycleDxfDrawing.name}: {file_name}"

    def part_turns(self):
        return [self.value(key) if key in self.params else 0.0 for key in TURNS]

    def set_values(self, values):
        super().set_values(values)
        if self.drawing is not None and self.drawing.part is not None and self.drawing.surfaces is None:
            # a program file from before the surfaces were saved
            try:
                self.set_drawing(self.drawing.part.drawing(*self.part_turns()), self.file_name)
            except DxfError:
                pass # OpenCASCADE isn't installed here

    def update_parameter(self, key, value):
        super().update_parameter(key, value)
        if key in TURNS and self.drawing is not None and self.drawing.part is not None:
            self.turn_error = ""
            try:
                self.set_drawing(self.drawing.part.drawing(*self.part_turns()), self.file_name)
            except DxfError as error:
                self.turn_error = str(error) # e.g. OpenCASCADE isn't installed here

    def shown(self):
        # the Drawing with the shown layers, None without a drawing
        if self.drawing is None:
            return None
        return self.drawing.shown_with(name for name in self.drawing.layers if self.params[LAYER + name][1])

    def bounds(self):
        # of all layers, so that the drawing stays in place when one is turned off
        return self.drawing.shown_with(self.drawing.layers).bounds()

    def placement(self):
        # (matrix, offset): matrix @ point of the drawing + offset is its place in the program
        low, high = self.bounds()
        origin = {"LOW": low, "CENTER": (low + high) / 2}.get(self.params["ORIGIN"][1], np.zeros(2))
        matrix = self.helper.create_rot_matrix(self.value("ROTATION")) * self.value("SCALE")
        return matrix, np.array([self.value("X"), self.value("Y")]) - matrix @ origin

    def element_z(self, heights):
        # program Z of heights of the drawing
        return self.value("Z") + heights * self.value("SCALE")

    def painter_paths(self):
        # [(height, all shown elements at it)] in the coordinates of the drawing
        drawing = self.shown()
        if "paths" not in drawing.cache:
            paths = {}
            for index in drawing.shown:
                path = paths.setdefault(drawing.height(index) or 0.0, QPainterPath())
                points = drawing.segments[index].points().tolist()
                path.moveTo(*points[0])
                for point in points[1:]:
                    path.lineTo(*point)
            drawing.cache["paths"] = list(paths.items())
        return drawing.cache["paths"]

    def solid(self):
        # the finished part in program coordinates, its top at Z: corners of its triangles (n, 3, 3) and ends of its
        # edges (m, 2, 3). None for a drawing
        part = self.drawing.part if self.drawing is not None else None
        if part is None or self.value("SCALE") <= 0:
            return None
        try:
            meshes = part.mesh()
        except DxfError:
            return None # OpenCASCADE isn't installed here, the contours are saved
        if not len(meshes[0]):
            return None
        angle_x, angle_y = self.part_turns()
        turn = rotation_y(angle_y) @ rotation_x(angle_x)
        top = self.drawing.top if self.drawing.top is not None else (meshes[0] @ turn[2]).max()
        matrix, offset = self.placement()
        place = np.zeros((3, 3))
        place[:2, :2], place[2, 2] = matrix, self.value("SCALE")
        return tuple(mesh @ (place @ turn).T + (*offset, self.value("Z") - top * place[2, 2]) for mesh in meshes[:2])

    def solid_direction(self, index):
        # of a triangle of solid(), in program coordinates: (True, direction out of the material) of a flat face,
        # (False, direction of the axis) of a cylinder or cone, (False, None) of another surface
        triangles, _, flat, axes = self.drawing.part.mesh()
        angle_x, angle_y = self.part_turns()
        turn = rotation_z(self.value("ROTATION")) @ rotation_y(angle_y) @ rotation_x(angle_x)
        if flat[index]:
            a, b, c = triangles[index]
            normal = np.cross(b - a, c - a)
            return True, turn @ normal / np.linalg.norm(normal)
        return False, None if np.isnan(axes[index]).any() else turn @ axes[index]

    def snap_points(self):
        if self.drawing is None:
            return []
        marks = self.shown().marks[:MAX_SNAP_POINTS]
        if not marks:
            return []
        matrix, offset = self.placement()
        points = np.array([point for point, _ in marks]) @ matrix.T + offset
        return [(x, y, self.value("Z")) for x, y in points.tolist()]

    ############################### program

    def create_gcode(self):
        # one line for the comment in the job, without the elements
        values = " ".join(f"{key}={self.params[key][1]}" for key in self.params if not key.startswith(LAYER))
        return f"{self.code} {values} {self.file_name}".strip()

    def program_gcode(self, tool, parents = ()):
        return "; " + self.create_gcode()

    def copies(self, parents = (), job = False):
        return [self] # a pattern repeats the cycles made from it, not the drawing

    def to_data(self):
        data = super().to_data()
        if self.drawing is not None:
            data["file"] = self.file_name
            data["drawing"] = self.drawing.to_data()
        return data

    def history_data(self):
        return {**super().to_data(), "file": self.file_name, "drawing": self.drawing and self.drawing.key()}

    @classmethod
    def new_from_data(cls, data):
        cycle = cls()
        try:
            cycle.set_drawing(Drawing.from_data(data["drawing"]), str(data.get("file", "")))
        except (AttributeError, IndexError, KeyError, TypeError, ValueError):
            pass # damaged, errors() tells it
        return cycle

    def errors(self, tool):
        errors = []
        if self.drawing is None:
            errors.append(CycleError(tr("The program file holds no drawing for it. Load the file again with \"Replace "
                                        "File\".")))
        elif self.turn_error:
            errors.append(CycleError(self.turn_error, TURNS[0]))
        elif not self.drawing.segments:
            errors.append(CycleError(tr("Nothing of the part can be milled from above in this orientation: it has no flat "
                                        "floors or vertical walls there. Turn it with the rotations around X and Y.")))
        if self.value("SCALE") <= 0:
            errors.append(CycleError(tr("Scale ({value}) must be above 0.").format(value=f"{self.value('SCALE'):g}"), "SCALE"))
        return errors

    def turn(self, angle_deg):
        self.params["ROTATION"][1] += angle_deg

    def hint(self, key):
        if key.startswith(LAYER):
            return tr("Ticked: the elements of this layer are shown and can be selected.")
        return super().hint(key)

    ############################### pictures

    def sketch_xy(self):
        outline = [(8, 6), (44, 6), (44, 22), (30, 34), (8, 34), (8, 6)]
        hole = sketch.circle(20, 20, 6)
        return [sketch.Area([(0, 0), (56, 0), (56, 42), (0, 42)], "stock"),
                sketch.Line(outline, "edge", ("SCALE", "ROTATION")), sketch.Line(hole, "edge", ("SCALE", "ROTATION")),
                sketch.Point((8, 6), ("X", "Y", "ORIGIN"))]

    def sketch_xz(self):
        return [sketch.Area([(0, 0), (56, 0), (56, 20), (0, 20)], "stock"),
                sketch.Line([(8, 20), (44, 20)], "path", ("Z",)), sketch.Text((26, 25), tr("Drawing"))]

    def paint_icon(self, painter):
        # a sheet with a contour
        painter.setPen(cycleIcon.pen(cycleIcon.OUTLINE, 1))
        painter.setBrush(Qt.white)
        painter.drawRect(1, 2, 14, 12)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(cycleIcon.pen(cycleIcon.WALL, 1.2))
        painter.drawPolyline(cycleIcon.polygon([(3.5, 11.5), (3.5, 7), (7, 4.5), (9, 4.5)]))
        painter.drawEllipse(8, 7, 4, 4)
