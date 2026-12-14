from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPen, QColor, QBrush, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import RoundedRect
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError
from Backend.i18n import tr


class CycleMillLine(Cycle):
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
        "STOCK_XY": [tr("Stock in XY"), 10],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    description = tr('Faces away material along a line. The line Start → End is the finished wall, the material (Stock in XY wide) **lies on its left side**, seen in the direction Start → End.')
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
        return errors

    def cut_shape(self, tool_radius):
        return RoundedRect(self.value("X_START"), self.value("Y_START"), self.value("X_END"), self.value("Y_END"),
                           self.value("STOCK_XY"), tool_radius, extend=tool_radius)

    def paint_icon(self, painter):
        # a straight band, the wall along one side
        cycleIcon.area(painter, self.color, None)
        painter.drawRect(QRectF(1, 4, 14, 7))
        painter.setPen(cycleIcon.pen(cycleIcon.WALL, 1.6))
        painter.drawLine(QPointF(1, 11), QPointF(15, 11))

    def size_handles(self):
        return [self.left_size_handle("STOCK_XY")]

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        stock_xy = self.params["STOCK_XY"][1]
        start, end, dir, perp = self.helper.start_end(self.params, tool_radius)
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
        stock_z = -self.params["STOCK_Z"][1]
        z = -self.params["Z"][1]
        stock_xy = self.params["STOCK_XY"][1]

        start, end, dir, perp = self.helper.start_end(self.params, tool_radius)

        x_min = min(start[0], end[0], start[0] + perp[0]* stock_xy, end[0] + perp[0] * stock_xy)
        x_max = max(start[0], end[0], start[0] + perp[0] * stock_xy, end[0] + perp[0] * stock_xy)

        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, x_max - x_min, stock_z)
        rect.setPos(x_min, z)

        brush = QBrush(QColor(*self.color, transparency))
        rect.setBrush(brush)

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)

        scene.addItem(rect)
