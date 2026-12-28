from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPen, QColor, QBrush, Qt
from PySide6.QtGui import QPolygonF

import numpy as np

from Backend.cutShapes import RoundedRect
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError, EndZMixin, SizeHandle
from Backend.i18n import tr


class CycleMillLine(EndZMixin, Cycle):
    name = tr("Mill Line")
    moves = staticmethod(cycleMoves.mill_line)
    code = "Mill_Line"
    color = (39, 191, 36) # light green
    _default_params  = {
        "X_START": [tr("X Start Position"), 0],
        "Y_START": [tr("Y Start Position"), 0],
        "X_END": [tr("X End Position"), 0],
        "Y_END": [tr("Y End Position"), 0],
        "Z": [tr("Z Position"), 5],
        "Z_END": [tr("Z End Position"), 5],
        "OVERTRAVEL_START": [tr("Overtravel at Start"), 0],
        "OVERTRAVEL_END": [tr("Overtravel at End"), 0],
        "STOCK_XY": [tr("Stock in XY"), 10],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    # a mirrored copy runs End -> Start, the floor and the overtravels go with the points
    mirror_swapped_params = [("Z", "Z_END"), ("OVERTRAVEL_START", "OVERTRAVEL_END")]
    description = tr('Faces away material along a line. The line Start → End is the finished wall, the material (Stock in XY wide) **lies on its left side**, seen in the direction Start → End. **The floor can slope** from Z Position at Start to Z End Position at End.')
    _hints = {
        'X_START': tr('Start point of the finished wall. **The material to remove lies to the left of the direction Start → End.**'),
        'Y_START': tr('Start point of the finished wall. **The material to remove lies to the left of the direction Start → End.**'),
        'X_END': tr('End point of the finished wall.'),
        'Y_END': tr('End point of the finished wall.'),
        'STOCK_XY': tr('Stock in XY: width of the material **left of the line** that gets removed, measured perpendicular to the line. It is removed in equal side steps.'),
    }

    def sketch_xy(self):
        start, end = (10, 10), (70, 10)
        return [sketch.Area([(0, -10), (80, -10), (80, 10), (0, 10)], "stock"),
                sketch.Area([(10, 10), (70, 10), (70, 30), (10, 30)], "cut", ("STOCK_XY",)),
                sketch.Line([start, end], "wall"),
                *sketch.start_end(start, end),
                sketch.Dim((70, 10), (70, 30), ("STOCK_XY",), -6)]

    def sketch_xz(self):
        return sketch.side_view("step")

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        if self.value("STOCK_XY") < 0.1:
            errors.append(CycleError(tr("Stock in XY ({value}) must be at least 0.1.").format(value=f"{self.value('STOCK_XY'):g}"), "STOCK_XY"))
        errors += self.finish_errors(tool)
        if np.hypot(self.value("X_END") - self.value("X_START"), self.value("Y_END") - self.value("Y_START")) < 0.01:
            errors.append(CycleError(tr("Start and End are the same point."), None))
        return errors

    def cut_shape(self, tool_radius):
        x1, y1, z1, x2, y2, z2 = self.ends()
        return RoundedRect(x1, y1, x2, y2, self.value("STOCK_XY"), tool_radius, extend=tool_radius, floor=(z1, z2))

    def paint_icon(self, painter):
        # a straight band, the wall along one side
        cycleIcon.area(painter, self.color, None)
        painter.drawRect(QRectF(1, 4, 14, 7))
        painter.setPen(cycleIcon.pen(cycleIcon.WALL, 1.6))
        painter.drawLine(QPointF(1, 11), QPointF(15, 11))

    def size_handles(self):
        # the overtravels along the line on the outer edge of the band, so they don't lie on Start and End when they are 0
        x1, y1, x2, y2 = (self.value(k) for k in ("X_START", "Y_START", "X_END", "Y_END"))
        length = np.hypot(x2 - x1, y2 - y1)
        if length == 0:
            return [self.left_size_handle("STOCK_XY")]
        u = np.array([x2 - x1, y2 - y1]) / length
        outer = np.array([-u[1], u[0]]) * max(self.value("STOCK_XY"), 0)
        return [self.left_size_handle("STOCK_XY"),
                SizeHandle("OVERTRAVEL_START", tuple(np.array([x1, y1]) + outer), tuple(-u)),
                SizeHandle("OVERTRAVEL_END", tuple(np.array([x2, y2]) + outer), tuple(u))]

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        stock_xy = self.params["STOCK_XY"][1]
        cut_x1, cut_y1, _, cut_x2, cut_y2, _ = self.ends() # with the overtravels
        cut = {"X_START": [None, cut_x1], "Y_START": [None, cut_y1], "X_END": [None, cut_x2], "Y_END": [None, cut_y2]}
        start, end, dir, perp = self.helper.start_end(cut, tool_radius)
        transparency = self.helper.set_transparency(highlight)
        brush = QBrush(QColor(*self.color, transparency))
        scene.paint_rectangle(start[0], start[1], end[0], end[1], -stock_xy, brush, tool_radius)
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setCosmetic(True)
        pen.setWidth(2)
        scene.addLine(x, y, x2, y2, pen)
        scene.addLine(x2, y2, x2 + perp[0] - 2 * dir[0], y2 + perp[1] - 2 * dir[1], pen)
        scene.addLine(x2, y2, x2 - perp[0] - 2 * dir[0], y2 - perp[1] - 2 * dir[1], pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        scene.addPolygon(QPolygonF([QPointF(x, -z) for x, z in self.xz_outline(tool_radius)]), pen,
                         QColor(*self.color, self.helper.set_transparency(highlight)))
