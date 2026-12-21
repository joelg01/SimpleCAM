from PySide6.QtCore import QPointF
from PySide6.QtGui import QPen, QColor, Qt
from PySide6.QtGui import QPolygonF

from Backend.cutShapes import Capsule
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, EndZMixin
from Backend.i18n import tr


class CycleMillSlot(EndZMixin, Cycle):
    name = tr("Mill Slot")
    moves = staticmethod(cycleMoves.mill_slot)
    code = "Mill_Slot"
    color = (236, 66, 245) # pink
    _default_params = {
        "X_START": [tr("X Start Position"), 0],
        "Y_START": [tr("Y Start Position"), 0],
        "X_END": [tr("X End Position"), 10],
        "Y_END": [tr("Y End Position"), 0],
        "Z": [tr("Z Position"), 5],
        "Z_END": [tr("Z End Position"), 5],
        "OVERTRAVEL_START": [tr("Overtravel at Start"), 0],
        "OVERTRAVEL_END": [tr("Overtravel at End"), 0],
        "STOCK_Z": [tr("Stock in Z"), 5]
    }
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    mirror_keeps_direction = True # the same on both sides, and a mirrored copy has to plunge at its mirrored Start
    description = tr('Mills a slot **as wide as the tool**, with the tool center moving from Start to End. Each pass plunges at Start, or before it by the overtravel, which lengthens the slot along its line. The step down is limited further because the full tool width cuts. **The floor can slope** from Z Position at Start to Z End Position at End.')
    _hints = {
        'X_START': tr('Start of the slot (tool center). **The tool plunges here on every pass**, before it with an overtravel at Start.'),
        'Y_START': tr('Start of the slot (tool center). **The tool plunges here on every pass**, before it with an overtravel at Start.'),
        'X_END': tr('End of the slot (tool center).'),
        'Y_END': tr('End of the slot (tool center).'),
    }

    def sketch_xy(self):
        cut = sketch.rounded_rect(4, 4, 66, 16, 6)
        return [sketch.Area([(0, 0), (70, 0), (70, 20), (0, 20)], "stock"),
                sketch.Area(cut, "cut"),
                sketch.Line(cut + cut[:1], "wall"),
                *sketch.start_end((10, 10), (60, 10))]

    def errors(self, tool):
        return self.stock_z_errors(tool)

    def cut_shape(self, tool_radius):
        x1, y1, z1, x2, y2, z2 = self.ends()
        return Capsule(x1, y1, x2, y2, tool_radius, (z1, z2))

    def paint_icon(self, painter):
        # a line as wide as the tool with round ends, like the views
        cycleIcon.stroke(painter, self.color, 6)
        painter.drawLine(QPointF(4, 11), QPointF(12, 5))

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        transparency = min(255, self.helper.set_transparency(highlight) + 60) # the narrow slot needs more contrast

        # slot = line with the tool diameter as width and round ends, lengthened by the overtravels
        slot_pen = QPen(QColor(*self.color, transparency))
        slot_pen.setWidthF(2 * tool_radius)
        slot_pen.setCapStyle(Qt.RoundCap)
        cut_x1, cut_y1, _, cut_x2, cut_y2, _ = self.ends()
        scene.addLine(cut_x1, -cut_y1, cut_x2, -cut_y2, slot_pen)

        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setCosmetic(True)
        pen.setWidth(2)
        scene.addLine(x, y, x2, y2, pen)
        start, end, dir, perp = self.helper.start_end(self.params)
        scene.addLine(x2, y2, x2 + perp[0] - 2 * dir[0], y2 + perp[1] - 2 * dir[1], pen)
        scene.addLine(x2, y2, x2 - perp[0] - 2 * dir[0], y2 - perp[1] - 2 * dir[1], pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        transparency = min(255, self.helper.set_transparency(highlight) + 60) # the narrow slot needs more contrast
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        scene.addPolygon(QPolygonF([QPointF(x, -z) for x, z in self.xz_outline(tool_radius)]), pen,
                         QColor(*self.color, transparency))
