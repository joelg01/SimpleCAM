import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtGui import QPen, QColor, QBrush, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import RoundedRect
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError
from Backend.i18n import tr


class CycleMillOpenRectPocket(Cycle):
    name = tr("Open Rect Pocket")
    moves = staticmethod(cycleMoves.mill_open_rect_pocket)
    code = "Mill_Open_Rect_Pocket"
    color = (255, 241, 38) # yellow
    _default_params = {
        "X_START": [tr("X Start Position"), 0],
        "Y_START": [tr("Y Start Position"), 0],
        "X_END": [tr("X End Position"), 0],
        "Y_END": [tr("Y End Position"), 0],
        "Z": [tr("Z Position"), 5],
        "CORNER_RADIUS": [tr("Corner Radius"), 5],
        "STOCK_XY": [tr("Stock in XY"), 10],
        "STOCK_Z": [tr("Stock in Z"), 10],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    description = tr('Mills a pocket that is open on one side. The line Start → End is the closed side wall, the pocket **extends Stock in XY to its left** (seen in the direction Start → End) and is limited by the perpendicular lines through Start and End.')
    _hints = {
        'X_START': tr('First corner of the pocket, on the closed side wall.'),
        'Y_START': tr('First corner of the pocket, on the closed side wall.'),
        'X_END': tr('Second corner of the pocket, on the closed side wall.'),
        'Y_END': tr('Second corner of the pocket, on the closed side wall.'),
        'CORNER_RADIUS': tr('Corner Radius: radius of the two inner corners at Start and End. **Must be at least 1 mm larger than the tool radius, and Start → End must be at least 2 × Corner Radius long.**'),
        'STOCK_XY': tr('Stock in XY: depth of the pocket away from the wall, measured perpendicular to Start → End.'),
    }

    def sketch_xy(self):
        cut = sketch.rounded_rect(20, 0, 70, 30, 8, (True, True, False, False))
        return [sketch.Area([(0, -15), (90, -15), (90, 30), (0, 30)], "stock"),
                sketch.Area(cut, "cut", ("STOCK_XY",)),
                sketch.Line(cut[-1:] + cut[:-1], "wall"),
                *sketch.start_end((20, 0), (70, 0)),
                sketch.radius(28, 8, 8, 225, ("CORNER_RADIUS",)),
                sketch.Dim((70, 0), (70, 30), ("STOCK_XY",), -10)]

    def sketch_xz(self):
        return sketch.side_view("step")

    def errors(self, tool):
        errors = []
        r_corner = self.value("CORNER_RADIUS")
        if tool is not None:
            r_tool = tool.values["diameter"] / 2
            if r_corner - r_tool < 1:
                errors.append(CycleError(tr("Corner Radius ({radius}) must be at least 1 larger than the tool radius "
                                            "({tool}).").format(radius=f"{r_corner:g}", tool=f"{r_tool:g}"),
                                         "CORNER_RADIUS"))
            elif r_corner - r_tool - self.finish_allowance(tool) <= 0:
                errors.append(CycleError(tr("Corner Radius ({radius}) must be larger than the tool radius + Finishing "
                                            "Allowance ({sum}).").format(radius=f"{r_corner:g}",
                                                                         sum=f"{r_tool + self.finish_allowance(tool):g}"),
                                         "FINISH_ALLOWANCE"))
        errors += self.stock_z_errors(tool)
        if self.value("STOCK_XY") < 0.1:
            errors.append(CycleError(tr("Stock in XY ({value}) must be at least 0.1.").format(value=f"{self.value('STOCK_XY'):g}"), "STOCK_XY"))
        errors += self.finish_errors(tool)
        length = np.hypot(self.value("X_END") - self.value("X_START"), self.value("Y_END") - self.value("Y_START"))
        if length < 2 * r_corner:
            errors.append(CycleError(tr("Start → End ({length}) must be at least 2 × Corner Radius ({minimum}) long.").format(
                length=f"{length:g}", minimum=f"{2 * r_corner:g}")))
        return errors

    def cut_shape(self, tool_radius):
        return RoundedRect(self.value("X_START"), self.value("Y_START"), self.value("X_END"), self.value("Y_END"),
                           self.value("STOCK_XY"), self.value("CORNER_RADIUS"))

    def paint_icon(self, painter):
        # a rectangle open at the top, walls on the other three sides
        cycleIcon.area(painter, self.color, None)
        painter.drawRect(QRectF(2, 1, 12, 12))
        painter.setPen(cycleIcon.pen(cycleIcon.WALL, 1.6))
        painter.drawPolyline(cycleIcon.polygon([(2, 1), (2, 13), (14, 13), (14, 1)]))

    def size_handles(self):
        return [self.left_size_handle("STOCK_XY")]

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        r = self.params["CORNER_RADIUS"][1]
        stock_xy = self.params["STOCK_XY"][1]
        start, end, dir, perp = self.helper.start_end(self.params)
        transparency = self.helper.set_transparency(highlight)
        brush = QBrush(QColor(*self.color, transparency))
        scene.paint_rectangle(x, y, x2, y2, -stock_xy, brush, r)
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setCosmetic(True)
        pen.setWidth(2)
        scene.addLine(x, y, x2, y2, pen) # main line
        dx = perp[0] * stock_xy
        dy = perp[1] * stock_xy
        scene.addLine(x, y, x + dx, y + dy, pen) # line in with arrow
        scene.addLine(x, y, x + 2 * perp[0] - dir[0], y + 2 * perp[1] - dir[1], pen)
        scene.addLine(x, y, x + 2 * perp[0] + dir[0], y + 2 * perp[1] + dir[1], pen)
        scene.addLine(x2, y2, x2 + dx, y2 + dy, pen) # line out

    def paint_xz(self, scene, tool_radius, highlight = False):
        stock_z = -self.params["STOCK_Z"][1]
        z = -self.params["Z"][1]
        stock_xy = self.params["STOCK_XY"][1]

        start, end, dir, perp = self.helper.start_end(self.params)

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
