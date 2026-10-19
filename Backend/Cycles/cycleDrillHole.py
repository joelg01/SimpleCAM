from PySide6.QtGui import QPen, QColor, QBrush, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cycle import Cycle
from Backend.cyclehelper import TOOL_RADIUS


class CycleDrillHole(Cycle):
    name = "Drill Hole"
    code = "Drill_Hole"
    _default_params = {
        "X": ["X Position", 0],
        "Y": ["Y Position", 0],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5]
    }
    _points = [("X", "Y")]
    description = 'Drills a hole at one position, pecking in passes of Step Z and retracting to the approach height after each peck.'
    _hints = {
        'X': 'Position of the hole center.',
        'Y': 'Position of the hole center.',
    }

    def paint_xy(self, scene, highlight = False):
        x = self.params["X"][1]
        y = -self.params["Y"][1]
        transparency = self.helper.set_transparency(highlight)

        circle = scene.addEllipse(-TOOL_RADIUS, -TOOL_RADIUS, 2 * TOOL_RADIUS, 2 * TOOL_RADIUS)
        circle.setBrush(QBrush(QColor(180, 120, 255, transparency))) # light purple
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(3)
        circle.setPen(pen)
        circle.setPos(x, y)

        # cross at the hole center
        d = 1.5 * TOOL_RADIUS
        scene.addLine(x - d, y, x + d, y, pen)
        scene.addLine(x, y - d, x, y + d, pen)

    def paint_xz(self, scene, highlight = False):
        x = self.params["X"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]

        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, 2 * TOOL_RADIUS, stock_z)
        rect.setPos(x - TOOL_RADIUS, z)
        rect.setBrush(QBrush(QColor(180, 120, 255, transparency))) # light purple

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        rect.setPen(pen)

        scene.addItem(rect)
