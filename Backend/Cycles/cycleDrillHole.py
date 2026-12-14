from PySide6.QtCore import QPointF
from PySide6.QtGui import QPen, QColor, QBrush, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import Disk
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle
from Backend.i18n import tr


class CycleDrillHole(Cycle):
    name = tr("Drill Hole")
    moves = staticmethod(cycleMoves.drill_hole)
    code = "Drill_Hole"
    color = (180, 120, 255) # light purple
    _default_params = {
        "X": [tr("X Position"), 0],
        "Y": [tr("Y Position"), 0],
        "Z": [tr("Z Position"), 5],
        "STOCK_Z": [tr("Stock in Z"), 5]
    }
    _points = [("X", "Y")]
    description = tr('Drills a hole at one position, pecking in passes of Step Z and retracting to the approach height after each peck.')
    _hints = {
        'X': tr('Position of the hole center.'),
        'Y': tr('Position of the hole center.'),
    }

    def sketch_xy(self):
        hole = sketch.circle(0, 0, 6)
        return [sketch.Area([(-15, -15), (15, -15), (15, 15), (-15, 15)], "stock"),
                sketch.Area(hole, "cut"),
                sketch.Line(hole, "wall"),
                sketch.Point((0, 0), ("X", "Y"))]

    def sketch_xz(self):
        return sketch.side_view("drill")

    def errors(self, tool):
        return self.stock_z_errors(tool)

    def cut_shape(self, tool_radius):
        return Disk(self.value("X"), self.value("Y"), tool_radius)

    def paint_icon(self, painter):
        # a small hole with its center cross
        c = cycleIcon.CENTER
        cycleIcon.area(painter, self.color)
        painter.drawEllipse(QPointF(c, c), 4.5, 4.5)
        painter.setPen(cycleIcon.pen(cycleIcon.OUTLINE, 1))
        painter.drawLine(QPointF(c - 7, c), QPointF(c + 7, c))
        painter.drawLine(QPointF(c, c - 7), QPointF(c, c + 7))

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X"][1]
        y = -self.params["Y"][1]
        transparency = self.helper.set_transparency(highlight)

        circle = scene.addEllipse(-tool_radius, -tool_radius, 2 * tool_radius, 2 * tool_radius)
        circle.setBrush(QBrush(QColor(*self.color, transparency)))
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(2)
        circle.setPen(pen)
        circle.setPos(x, y)

        # cross at the hole center
        d = 0.4 * tool_radius # inside the circle
        scene.addLine(x - d, y, x + d, y, pen)
        scene.addLine(x, y - d, x, y + d, pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        x = self.params["X"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]

        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, 2 * tool_radius, stock_z)
        rect.setPos(x - tool_radius, z)
        rect.setBrush(QBrush(QColor(*self.color, transparency)))

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)

        scene.addItem(rect)
