import os

import numpy as np
from PySide6.QtGui import QPainterPath
from PySide6.QtCore import Qt

from Backend import cycleIcon, sketch
from Backend.cycle import Cycle, CycleError
from Backend.dxfDrawing import Drawing, DxfDrawing
from Backend.i18n import tr


LAYER = "LAYER:" # start of the parameter keys of the layers, 1 or 0: shown or not
FAR = 2000 # mm: a drawing further from its own zero is placed by its lower left corner instead
MAX_SNAP_POINTS = 3000 # they are searched on every move of the mouse


class CycleDxfDrawing(Cycle):
    """
    A DXF drawing in the program: shown where it lies on the part, also on a turned one, mills nothing. Cycles are made
    from its contours (Backend/contours.py), they copy the geometry and don't change with the drawing.
    The elements are saved in the program file (Drawing.to_data), so the DXF file isn't needed any more.
    """
    name = tr("DXF Drawing")
    code = "DXF_Drawing"
    color = (40, 40, 40)
    other = True
    reference = True
    file_types = tr("DXF Files (*.dxf);;All Files (*)")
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
    description = tr('Shows a DXF drawing on the part and mills nothing. **Drag one of its lines to move it.** **Click a contour in the 2D view** (Ctrl + click '
                     'adds more) and choose above the view what to mill there: the new cycle gets **a copy of the contour** '
                     'that you can change, moving the drawing later doesn\'t move it. **After Rotate Axes the drawing lies '
                     'in the tilted plane.**')
    _hints = {
        'X': tr('X Position: where the Reference Point of the drawing lies. Dragging the drawing in the view moves it too.'),
        'Y': tr('Y Position: where the Reference Point of the drawing lies. Dragging the drawing in the view moves it too.'),
        'Z': tr('Z Position: height of the plane the drawing lies in. **New cycles start there**: it is the top of their '
                'material, so usually the surface to mill.'),
        'ORIGIN': tr('Reference Point: the point of the drawing that lies at X and Y, and that it turns and scales around.'),
        'ROTATION': tr('Rotation Angle: turns the drawing counterclockwise around its Reference Point, in degrees.'),
        'SCALE': tr('Scale: multiplies the size of the drawing, 1 keeps it. The unit of the file is already converted to '
                    'mm.'),
    }

    def __init__(self, gcode = ""):
        super().__init__(gcode)
        self.drawing = None # Backend/dxfDrawing.py, shared by all copies
        self.file_name = ""

    ############################### the drawing

    @classmethod
    def from_file(cls, file_path):
        # raises DxfError or OSError
        cycle = cls()
        cycle.load_file(file_path)
        return cycle

    def load_file(self, file_path):
        # also instead of the drawing it has, that keeps the position and which layers are shown
        drawing = DxfDrawing(file_path)
        self.set_drawing(drawing, os.path.basename(file_path))
        self.description = type(self).description + "\n" + tr("Loaded {file} ({unit}).").format(
            file=self.file_name, unit=drawing.unit)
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
        for name, shown in drawing.layers.items():
            self.params[LAYER + name] = [tr("Layer {name}").format(name=name), old.get(LAYER + name, int(shown))]
        self.bool_params = [key for key in self.params if key.startswith(LAYER)]
        self.name = f"{CycleDxfDrawing.name}: {file_name}"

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

    def painter_path(self):
        # all shown elements in the coordinates of the drawing
        drawing = self.shown()
        if "path" not in drawing.cache:
            path = QPainterPath()
            for index in drawing.shown:
                points = drawing.segments[index].points().tolist()
                path.moveTo(*points[0])
                for point in points[1:]:
                    path.lineTo(*point)
            drawing.cache["path"] = path
        return drawing.cache["path"]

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
        values = " ".join(f"{key}={self.params[key][1]}" for key in self._default_params)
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
            errors.append(CycleError(tr("The program file holds no drawing for it. Load the DXF file again with \"Replace "
                                        "File\".")))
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
