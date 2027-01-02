import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen, Qt

from Backend import cycleIcon, cycleMoves, sketch
from Backend.cutShapes import Disk, Union
from Backend.cycle import Cycle, CycleError
from Backend.i18n import tr
from Backend.profilePath import PathError

POINT_PREFIX = "; Point:" # comment lines with the holes in the job
SAME_POINT = 0.01 # holes closer together are the same one


def parse_points(text):
    # [(x, y)] of the lines "X10 Y20", a missing X or Y keeps the last value. Empty lines and text after ; are ignored
    points = []
    for number, raw in enumerate(text.splitlines(), start=1):
        words = raw.split(";", 1)[0].upper().split()
        if not words:
            continue
        values = {}
        for word in words:
            try:
                value = float(word[1:])
            except ValueError:
                value = None
            if word[0] not in "XY" or value is None or not np.isfinite(value):
                raise PathError(tr("Holes line {line}: \"{word}\" is not X or Y with a number, e.g. X10 Y20.").format(
                    line=number, word=word), number)
            values[word[0]] = value
        if not points and len(values) < 2:
            raise PathError(tr("Holes line {line}: the first hole needs X and Y, e.g. X10 Y20.").format(line=number), number)
        last = points[-1] if points else (0.0, 0.0)
        points.append((values.get("X", last[0]), values.get("Y", last[1])))
    if not points:
        raise PathError(tr("There are no holes yet, write one per line, e.g. X10 Y20."))
    return points


def points_text(points):
    return "\n".join(f"X{round(float(x), 4) + 0.0:.10g} Y{round(float(y), 4) + 0.0:.10g}" for x, y in points) # no -0


class CycleDrillPoints(Cycle):
    """Drills a hole like Drill Hole at each point of a list."""
    name = tr("Drill Points")
    code = "Drill_Points"
    color = (150, 90, 230) # purple, darker than Drill Hole
    moves = True # the moves come from write_toolpath
    text_params = ["POINTS"]
    drawing_params = ["POINTS"]
    collected_params = ["POINTS"]
    bool_params = ["SHORTEST"]
    _default_params = {
        "POINTS": [tr("Holes"), "X0 Y0\nX20 Y0\nX20 Y20\nX0 Y20"],
        "Z": [tr("Z Position"), 5],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "SHORTEST": [tr("Shortest Way"), 1],
    }
    description = tr("Drills **many holes of the same depth** with one cycle, each one pecked in passes of Step Z like Drill Hole. "
                     "With \"From Geometry\" the holes come from the circles of a drawing.")
    _hints = {
        "POINTS": tr("Holes: the center of one hole per line, e.g. X10 Y20. A missing X or Y keeps the value of the line before. "
                     "**\"From Geometry\" adds the center of each circle you click in the view**, a click on one that is "
                     "already there removes it. In the view Shift + drag moves all holes."),
        "SHORTEST": tr("Shortest Way: the tool begins at the first hole of the list and takes **the others in the order with a "
                       "short way**. Off: in the order of the list."),
    }

    def sketch_xy(self):
        elements = [sketch.Area([(-10, -10), (50, -10), (50, 30), (-10, 30)], "stock")]
        centers = [(0, 0), (22, 4), (40, 20), (12, 21)]
        for center in centers:
            hole = sketch.circle(*center, 5)
            elements += [sketch.Area(hole, "cut"), sketch.Line(hole, "wall")]
        elements += [sketch.Line(centers, "path", ("SHORTEST",), True)]
        return elements + [sketch.Point(center, ("POINTS",)) for center in centers]

    def sketch_xz(self):
        return sketch.side_view("drill")

    ############################### holes

    def points(self):
        # raises PathError
        return parse_points(str(self.params["POINTS"][1]))

    def known_points(self):
        # none while the text can't be read, the error shows it
        try:
            return self.points()
        except PathError:
            return []

    def set_points(self, points):
        # a text that can't be read stays as it was typed
        if points:
            self.params["POINTS"][1] = points_text(points)

    def take_contour(self, key, path):
        # a circle clicked in a drawing: its center becomes a hole, or isn't one any more. Raises PathError
        circle = path.circle()
        if circle is None:
            raise PathError(tr("This contour isn't a circle, a hole needs one."))
        points = self.known_points()
        left = [point for point in points if np.hypot(*(np.array(point) - circle[0])) >= SAME_POINT]
        if len(left) == len(points):
            left.append(tuple(circle[0]))
        self.params["POINTS"][1] = points_text(left)

    def summary(self):
        points = self.known_points()
        try:
            return tr("{count} holes").format(count=len(points)) + f" Z{round(self.value('Z'), 2) + 0.0:g}" if points else ""
        except ValueError:
            return ""

    ############################### the job

    def create_gcode(self):
        header = " ".join([self.code] + [f"{key}={value[1]}" for key, value in self.params.items() if key != "POINTS"])
        return "\n".join([header] + [f"{POINT_PREFIX} {line}" for line in str(self.params["POINTS"][1]).splitlines()])

    def write_toolpath(self, path, tool):
        points = []
        for point in self.points():
            if all(np.hypot(point[0] - x, point[1] - y) >= SAME_POINT for x, y in points):
                points.append(point) # a hole listed twice is drilled once
        if self.value("SHORTEST"):
            points = cycleMoves.shortest_way(tuple(points))
        cycleMoves.drill_holes(path, points, {key: self.value(key) for key in ("Z", "STOCK_Z")}, cycleMoves.ToolData(tool))

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        try:
            self.points()
        except PathError as error:
            errors.append(CycleError(error.text, "POINTS"))
        return errors

    ############################### shift, rotate and handles

    def movable(self):
        return True

    def transform(self, point, rotation, mirrored):
        self.set_points([point(x, y) for x, y in self.known_points()])

    def shift(self, shift_x, shift_y, shift_z):
        self.params["Z"][1] += shift_z
        self.set_points([(x + shift_x, y + shift_y) for x, y in self.known_points()])

    def rotation_center(self):
        return np.array((self.known_points() or [(0.0, 0.0)])[0])

    def rotate(self, angle_deg, center):
        r = self.helper.create_rot_matrix(angle_deg)
        self.set_points([center + r.dot(np.array(point) - center) for point in self.known_points()])

    def handle_points(self):
        return self.known_points()

    def drag_state(self):
        return {"POINTS": self.params["POINTS"][1]}

    def drag_handle(self, state, index, x, y, whole):
        self.restore_drag_state(state)
        points = [np.array(point) for point in self.points()]
        offset = np.array([x, y]) - points[index]
        self.set_points([point + offset if whole or number == index else point for number, point in enumerate(points)])

    ############################### visualization

    def cut_shape(self, tool_radius):
        points = self.known_points()
        return Union([Disk(x, y, tool_radius) for x, y in points]) if points else None

    def paint_icon(self, painter):
        cycleIcon.area(painter, self.color)
        for x, y in ((4, 4), (12, 4), (4, 12), (12, 12)):
            painter.drawEllipse(QPointF(x, y), 2.6, 2.6)

    def paint_xy(self, scene, tool_radius, highlight = False):
        # one item for all holes and one for their crosses
        holes, crosses = QPainterPath(), QPainterPath()
        holes.setFillRule(Qt.WindingFill)
        d = 0.4 * tool_radius
        for x, y in self.known_points():
            holes.addEllipse(QPointF(x, -y), tool_radius, tool_radius)
            crosses.moveTo(x - d, -y)
            crosses.lineTo(x + d, -y)
            crosses.moveTo(x, -y - d)
            crosses.lineTo(x, -y + d)
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(2)
        scene.addPath(holes, pen, QBrush(QColor(*self.color, self.helper.set_transparency(highlight))))
        scene.addPath(crosses, pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        # holes behind each other are one rectangle
        area = QPainterPath()
        area.setFillRule(Qt.WindingFill)
        top, height = -self.value("Z") - self.value("STOCK_Z"), self.value("STOCK_Z")
        for x in sorted({round(x, 3) for x, _ in self.known_points()}):
            area.addRect(x - tool_radius, top, 2 * tool_radius, height)
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        scene.addPath(area, pen, QBrush(QColor(*self.color, self.helper.set_transparency(highlight))))
