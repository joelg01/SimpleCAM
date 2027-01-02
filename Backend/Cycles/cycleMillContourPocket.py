import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen, Qt

from Backend import contourPocket, cycleIcon, sketch
from Backend.contourPocket import islands_text, parse_islands
from Backend.cutShapes import Polygons
from Backend.cycle import Cycle, CycleError
from Backend.cycleMoves import ToolData
from Backend.Cycles.cycleMillProfile import PATH_PREFIX, paint_polygons, placed_path
from Backend.i18n import tr
from Backend.profilePath import Path, PathError
from Backend.toolpath import TRAVEL_FEED


ISLAND_PREFIX = "; Island:" # comment lines with the islands in the job
LINK_FEED = 6000 # mm/min, through what is already cleared (between walls, so not as fast as over the top)


class CycleMillContourPocket(Cycle):
    """
    Clears the inside of a closed path of G1/G2/G3 lines except the islands in it, also given as closed paths.
    The moves come from Backend/contourPocket.py.
    """
    name = tr("Contour Pocket")
    code = "Mill_Contour_Pocket"
    color = (150, 205, 50) # yellow green
    moves = True # the moves come from write_toolpath
    text_params = ["PATH", "ISLANDS"]
    drawing_params = ["PATH", "ISLANDS"]
    bool_params = ["ADAPTIVE"]
    takes_closed_contours = True
    collected_params = ["ISLANDS"]
    _default_params = {
        "PATH": [tr("Path"), "G1 X0 Y0\nG1 X60 Y0\nG1 X60 Y40\nG1 X0 Y40\nG1 X0 Y0"],
        "ISLANDS": [tr("Islands"), "G0 X40 Y20\nG3 X40 Y20 I-10 J0"],
        "Z": [tr("Z Position"), 5],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
        "ADAPTIVE": [tr("Adaptive Clearing"), 0],
    }
    description = tr("Clears everything inside a closed path, **except the islands in it**. It is cut in rings from the "
                     "middle to the walls, entered on a ramp, then all walls get their finishing passes. **Where the tool "
                     "does not fit (a gap narrower than the tool), the material stays**, the views show it. With \"From Geometry\" "
                     "the path and the islands come from a drawing.")
    _hints = {
        "PATH": tr("Path: the outer wall of the pocket, one move per line. The first line is the start point (G1 X0 Y0), then "
                   "G1 X Y for a line, G2 (clockwise) or G3 (counterclockwise) X Y I J for an arc with its center at I J "
                   "relative to the start of the arc. **It has to end at its start.** Its direction doesn't matter. "
                   "**\"From Geometry\" copies a contour of a drawing**: press it, then click the contour in the view."),
        "ISLANDS": tr("Islands: what stays standing in the pocket, up to the top of the material. Closed paths like Path, "
                      "**each one begins with a G0 line** (its start point). Empty: no islands. **\"From Geometry\" adds the "
                      "contours you click in the view**, a click on one that is already an island removes it. In the view "
                      "Shift + drag on a corner moves the whole island."),
        "ADAPTIVE": tr("Adaptive Clearing: the tool steers along the material so that **its load always stays the same**, "
                       "with the whole **Step Z** of the tool as depth and a small side step (cutting cross-section / "
                       "depth). It uses the whole cutting edge and never cuts with its full width, except in narrow places, "
                       "which it clears in shallow layers. Off: rings from the middle to the walls. **The tool has to be "
                       "able to cut Step Z deep**, check it in the tool data. With the same tool data it is usually not faster than the rings: it "
                       "pays off when the tool gets a larger cutting cross-section or feed for it, which it can take because "
                       "the load has no peaks. The simulation shows how long both take."),
    }

    ############################### sketches

    def sketch_xy(self):
        outer = sketch.rounded_rect(0, 0, 60, 40, 8)
        islands = [sketch.circle(18, 22, 7), [(34, 12), (48, 12), (48, 28), (34, 28)]]
        elements = [sketch.Area([(-8, -8), (68, -8), (68, 48), (-8, 48)], "stock"),
                    sketch.Area(outer, "cut", ("PATH",))]
        elements += [sketch.Area(island, "stock", ("ISLANDS",)) for island in islands]
        elements.append(sketch.Line(outer + outer[:1], "wall", ("PATH",)))
        elements += [sketch.Line(list(island) + [island[0]], "wall", ("ISLANDS",)) for island in islands]
        return elements

    def sketch_xz(self):
        return sketch.side_view("stem")

    ############################### paths

    def texts(self):
        return str(self.params["PATH"][1]), str(self.params["ISLANDS"][1])

    def islands(self):
        return parse_islands(self.texts()[1])

    def contours(self):
        # the paths that can be read: [(parameter key, Path)], the outer one first
        result = []
        try:
            result.append(("PATH", Path.parse(self.texts()[0])))
        except PathError:
            pass
        try:
            result += [("ISLANDS", island) for island in self.islands()]
        except PathError:
            pass
        return result

    def set_contours(self, contours):
        # a parameter whose text can't be read stays as it was typed
        paths = [path for key, path in contours if key == "PATH"]
        islands = [path for key, path in contours if key == "ISLANDS"]
        if paths:
            self.params["PATH"][1] = paths[0].text()
        if islands:
            self.params["ISLANDS"][1] = islands_text(islands)

    def take_contour(self, key, path):
        # a contour clicked in a drawing for the parameter key (closed). An island is added, or removed if it is there
        if key == "PATH":
            self.params["PATH"][1] = path.text()
            return
        try:
            islands = self.islands()
        except PathError:
            islands = [] # unreadable, replaced
        left = [island for island in islands if not same_contour(island, path)]
        if len(left) == len(islands):
            left.append(path)
        self.params["ISLANDS"][1] = islands_text(left)

    ############################### the job

    def create_gcode(self):
        # the cycle in the job (as comments) and on the clipboard as text: its parameters and the paths
        header = " ".join([self.code] + [f"{key}={value[1]}" for key, value in self.params.items()
                                         if key not in self.text_params])
        path, islands = self.texts()
        return "\n".join([header] + [f"{PATH_PREFIX} {line}" for line in path.splitlines()]
                         + [f"{ISLAND_PREFIX} {line}" for line in islands.splitlines()])

    def tool_values(self, tool):
        return tool.values["diameter"] / 2, tool.values["cutting_area"], tool.values["step_z"]

    def pocket_moves(self, tool):
        # the moves of Backend/contourPocket.py, raises PathError
        z, stock_z = self.value("Z"), self.value("STOCK_Z")
        z_save = max(self.SAFE_DISTANCE_Z, z + stock_z + self.SAFE_DISTANCE_Z)
        moves, error = contourPocket.calculated(*self.texts(), z, stock_z, self.tool_values(tool), z_save,
                                                self.finish_allowance(tool), int(self.value("FINISH_PASSES")),
                                                bool(self.value("ADAPTIVE")))
        if error is not None:
            raise PathError(error.text, error.line, error.key)
        return moves

    def write_toolpath(self, path, tool):
        data = ToolData(tool)
        feeds = {"TRAVEL": TRAVEL_FEED, "ROUGH": data.feed, "PLUNGE": data.feed_plunge, "FINISH": data.feed_finish,
                 "LINK": max(LINK_FEED, data.feed)}
        z = self.value("Z") + self.value("STOCK_Z") + self.SAFE_DISTANCE_Z
        path.start(tool, data.rpm, max(self.SAFE_DISTANCE_Z, z))
        x = y = z = None # where the tool is, an axis that doesn't move isn't written
        for move in self.pocket_moves(tool):
            new_z = move.z if move.z != z else None
            if move.center is not None:
                path.arc(move.ccw, move.x, move.y, move.center[0] - x, move.center[1] - y, new_z,
                         f=feeds[move.feed] * move.slower)
            else:
                new_x, new_y = (move.x if move.x != x else None), (move.y if move.y != y else None)
                if (new_x, new_y, new_z) == (None, None, None):
                    continue
                path.line(new_x, new_y, new_z, f=feeds[move.feed])
            x, y, z = move.x, move.y, move.z
        path.stop_spindle()

    def errors(self, tool):
        errors = self.stock_z_errors(tool) + self.finish_errors(tool)
        try:
            contourPocket.region_of(*self.texts())
        except PathError as error:
            errors.append(CycleError(error.text, error.key or "PATH"))
            return errors
        if tool is None:
            return errors # all_errors() says that the tool is missing
        if min(tool.values["diameter"], tool.values["step_z"], tool.values["cutting_area"]) <= 0:
            errors.append(CycleError(tr("T{number} needs a diameter, Step Z and cutting cross-section above 0.").format(
                number=tool.number)))
        if not errors:
            error = None
            if self.value("ADAPTIVE"):
                # its moves can take some seconds, so here only what is known without them
                error = contourPocket.check(*self.texts(), self.tool_values(tool), self.finish_allowance(tool))
            else:
                try:
                    self.pocket_moves(tool)
                except PathError as caught:
                    error = caught
            if error is not None:
                errors.append(CycleError(error.text, error.key or "PATH"))
        return errors

    def save_warning(self, tool, parents = ()):
        warning = super().save_warning(tool, parents)
        if warning is None:
            places = contourPocket.region_of(*self.texts()).left_over(tool.values["diameter"] / 2)
            if places:
                return tr("the tool doesn't fit everywhere in the pocket, material stays standing there (places: {count}).").format(
                    count=places)
        return warning

    ############################### shift, rotate and handles

    def movable(self):
        return True

    def transform_paths(self, function, vector_function):
        self.set_contours([(key, path.transformed(function, vector_function)) for key, path in self.contours()])

    def transform(self, point, rotation, mirrored):
        self.set_contours([(key, placed_path(path, point, mirrored)) for key, path in self.contours()])

    def shift(self, shift_x, shift_y, shift_z):
        self.params["Z"][1] += shift_z
        self.transform_paths(lambda p: p + np.array([shift_x, shift_y]), lambda v: v)

    def rotation_center(self):
        contours = self.contours()
        return contours[0][1].start if contours else np.zeros(2) # an unreadable path isn't turned

    def rotate(self, angle_deg, center):
        r = self.helper.create_rot_matrix(angle_deg)
        self.transform_paths(lambda p: center + r.dot(p - center), lambda v: r.dot(v))

    def handle_points(self):
        # the corners of the outer path, then those of the islands
        return [tuple(float(value) for value in point) for _, path in self.contours() for point in path.vertices()]

    def z_handle_points(self):
        # in the middle of the outer path, not of all corners: an island may be anywhere
        points = super().z_handle_points()
        contours = self.contours()
        if not points or not contours:
            return points
        corners = np.array(contours[0][1].vertices())
        x, y = (corners.min(axis=0) + corners.max(axis=0)) / 2
        return [(float(x), float(y), z) for _, _, z in points]

    def drag_state(self):
        return {"PATH": self.params["PATH"][1], "ISLANDS": self.params["ISLANDS"][1]}

    def drag_handle(self, state, index, x, y, whole):
        # a corner moved, arcs keep their angle. Whole: a corner of the outer path moves the pocket, one of an island
        # only that island
        self.restore_drag_state(state)
        contours = self.contours()
        number = 0
        while index >= len(contours[number][1].vertices()):
            index -= len(contours[number][1].vertices())
            number += 1
        key, path = contours[number]
        if not whole:
            contours[number] = (key, path.with_vertex(index, (x, y)))
        else:
            offset = np.array([x, y]) - path.vertices()[index]
            for k in range(len(contours)) if key == "PATH" else [number]:
                contours[k] = (contours[k][0], contours[k][1].transformed(lambda p: p + offset, lambda v: v))
        self.set_contours(contours)

    ############################### visualization

    def cut_shape(self, tool_radius):
        # without the places the tool doesn't get into
        try:
            polygons = contourPocket.removed_polygons(*self.texts(), tool_radius)
        except PathError:
            return None
        return Polygons(polygons) if polygons else None

    def paint_icon(self, painter):
        cycleIcon.area(painter, self.color)
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        path.addPolygon(cycleIcon.polygon([(2, 3), (11, 2), (14, 7), (13, 14), (4, 13), (2, 3)]))
        path.addEllipse(QPointF(8, 8), 2.4, 2.4)
        painter.drawPath(path)

    def paint_xy(self, scene, tool_radius, highlight = False):
        shape = self.cut_shape(tool_radius)
        if shape is not None:
            paint_polygons(scene, shape.outline(), QColor(*self.color, self.helper.set_transparency(highlight)))
        walls = QPainterPath()
        for _, path in self.contours():
            points = path.points()
            walls.moveTo(points[0][0], -points[0][1])
            for x, y in points[1:]:
                walls.lineTo(x, -y)
        pen = QPen(QColor(255, 0, 0)) # red line
        pen.setCosmetic(True)
        pen.setWidth(2)
        scene.addPath(walls, pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        shape = self.cut_shape(tool_radius)
        if shape is None:
            return
        x_min, _, x_max, _ = shape.bounds()
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        brush = QBrush(QColor(*self.color, self.helper.set_transparency(highlight)))
        scene.addRect(x_min, -self.value("Z") - self.value("STOCK_Z"), x_max - x_min, self.value("STOCK_Z"), pen, brush)


def same_contour(a, b):
    # whether two closed paths run along the same line, their start and direction don't matter
    return bool(a.distances(np.array(b.vertices())).max() < 0.01 and b.distances(np.array(a.vertices())).max() < 0.01
                and abs(abs(a.signed_area()) - abs(b.signed_area())) < 0.01 * abs(b.signed_area()) + 0.01)
