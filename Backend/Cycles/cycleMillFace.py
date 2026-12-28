import numpy as np
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPen, QColor, QBrush, QPolygonF, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import RoundedRect
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError
from Backend.i18n import tr


class CycleMillFace(Cycle):
    name = tr("Face Surface")
    moves = staticmethod(cycleMoves.mill_face)
    code = "Mill_Face"
    color = (64, 200, 220) # cyan
    _default_params = {
        "X_START": [tr("X Start Position"), 0],
        "Y_START": [tr("Y Start Position"), 0],
        "X_END": [tr("X End Position"), 50],
        "Y_END": [tr("Y End Position"), 0],
        "WIDTH": [tr("Width"), 30],
        "Z": [tr("Z Position"), -1],
        "STOCK_Z": [tr("Stock in Z"), 1],
        "FINISH": [tr("Finish Last Layer"), 0],
    }
    bool_params = ["FINISH"]
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    description = (tr('Faces a rectangular surface flat. The line Start → End is one edge, the surface **extends Width to its left** '
                   '(seen in the direction Start → End). Each layer enters from outside at the corner left of Start and '
                   '**spirals clockwise from the edges to the middle**, so the material is always on the right of the tool '
                   '(climb milling) and it does not lift within a layer. '
                   '**It enters from outside and reaches past the edges, so the surface must be open on all sides** '
                   '(e.g. the top of the stock). Like the other cycles it takes **as few layers as the Step Z of the tool '
                   'allows**, and the rings are as far apart as the cutting cross-section allows at that depth, '
                   '**at most 70 % of the tool diameter**. The outer ring takes no more, even on a surface as big as the '
                   'stock, so its tool center can run outside the edges.'))
    _hints = {
        'X_START': tr('First corner of the surface, on the edge Start → End.'),
        'Y_START': tr('First corner of the surface, on the edge Start → End.'),
        'X_END': tr('Second corner of the surface, on the edge Start → End.'),
        'Y_END': tr('Second corner of the surface, on the edge Start → End.'),
        'WIDTH': tr('Width: size of the surface perpendicular to Start → End, it lies **to the left of the direction Start → End**.'),
        'FINISH': tr('Finish Last Layer: **On mills the last layer (the finished surface) with the finishing feed** of the tool, '
                  'slower but cleaner. Off mills every layer with the normal feed.'),
    }

    @staticmethod
    def spiral(length, width, o_first, step_max, out):
        """
        Path of the tool center like cycleMoves.mill_face, as (s, t): s along Start → End, t to its left. From outside along the
        far edge, clockwise in rings o_first, o_first + step, ... inside the edges, to the middle line.
        o_first: offset of the outer ring (negative: outside the edges), out: distance of the entry outside the rectangle
        """
        short = min(length, width)
        if o_first >= short / 2:
            # narrower than the tool: one pass through the middle along the longer side
            if length >= width:
                return [(-out, width / 2), (length + out, width / 2)]
            return [(length / 2, width + out), (length / 2, -out)]
        rings = int(np.ceil((short / 2 - o_first) / step_max))
        step = (short / 2 - o_first) / rings
        path = [(-out, width - o_first)]
        for k in range(rings):
            o = o_first + k * step
            path += [(o, width - o), (length - o, width - o), (length - o, o), (o, o), (o, width - o - step)]
        o = short / 2
        for point in ((o, width - o), (length - o, width - o), (length - o, o)): # one side of the middle line is 0
            if np.hypot(point[0] - path[-1][0], point[1] - path[-1][1]) > 0.001:
                path.append(point)
        return path

    def sketch_xy(self):
        # the surface with the spiral of the tool center, entering from outside
        x0, y0, length, width = 15, 10, 60, 30
        path = [(x0 + s, y0 + t) for s, t in self.spiral(length, width, 3, 4, 10)]
        return [sketch.stock_rect(0, 0, 90, 50),
                sketch.Area([(x0, y0), (x0 + length, y0), (x0 + length, y0 + width), (x0, y0 + width)], "cut", ("WIDTH",)),
                sketch.Line(path, "path", (), True),
                *sketch.start_end((x0, y0), (x0 + length, y0)),
                sketch.Dim((x0 + length, y0), (x0 + length, y0 + width), ("WIDTH",), -8)]

    def sketch_xz(self):
        return sketch.side_view("step")

    def length(self):
        return np.hypot(self.value("X_END") - self.value("X_START"), self.value("Y_END") - self.value("Y_START"))

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        length = self.length()
        width = self.value("WIDTH")
        if length < 0.1 or width < 0.1:
            key = "WIDTH" if length >= 0.1 else None
            errors.append(CycleError(tr("Start → End ({length}) and Width ({width}) must be at least 0.1.").format(
                length=f"{length:g}", width=f"{width:g}"), key))
        return errors

    def shape(self):
        return RoundedRect(self.value("X_START"), self.value("Y_START"), self.value("X_END"), self.value("Y_END"),
                           self.value("WIDTH"), 0)

    def cut_shape(self, tool_radius):
        return self.shape()

    def paint_icon(self, painter):
        # a surface with the clockwise spiral over it (icon Y points down)
        cycleIcon.area(painter, self.color, None)
        painter.drawRect(QRectF(1, 2, 14, 12))
        painter.setPen(cycleIcon.pen(cycleIcon.OUTLINE, 1.1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPolyline(cycleIcon.polygon([(0, 3.5), (13.5, 3.5), (13.5, 12.5), (2.5, 12.5), (2.5, 6.5),
                                                (10.5, 6.5), (10.5, 9.5), (5.5, 9.5)]))

    def size_handles(self):
        return [self.left_size_handle("WIDTH")]

    def outline(self):
        # corners in scene coordinates (Y flipped)
        polygons = self.shape().outline()
        return [QPointF(x, -y) for x, y in polygons[0]] if polygons else []

    def paint_xy(self, scene, tool_radius, highlight = False):
        transparency = self.helper.set_transparency(highlight)
        item = scene.addPolygon(QPolygonF(self.outline()))
        item.setBrush(QBrush(QColor(*self.color, transparency)))
        outline = QPen(Qt.black)
        outline.setCosmetic(True)
        item.setPen(outline)

        # the edge Start → End with an arrow, the surface lies on its left
        pen = QPen(QColor(40, 40, 40))
        pen.setCosmetic(True)
        pen.setWidth(2)
        x, y = self.params["X_START"][1], -self.params["Y_START"][1]
        x2, y2 = self.params["X_END"][1], -self.params["Y_END"][1]
        start, end, dir, perp = self.helper.start_end(self.params)
        scene.addLine(x, y, x2, y2, pen)
        scene.addLine(x2, y2, x2 + perp[0] - 2 * dir[0], y2 + perp[1] - 2 * dir[1], pen)
        scene.addLine(x2, y2, x2 - perp[0] - 2 * dir[0], y2 - perp[1] - 2 * dir[1], pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        points = self.outline()
        if not points:
            return
        xs = [point.x() for point in points]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        rect = QGraphicsRectItem(0, 0, max(xs) - min(xs), stock_z)
        rect.setPos(min(xs), z)
        rect.setBrush(QBrush(QColor(*self.color, self.helper.set_transparency(highlight))))
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)
        scene.addItem(rect)
