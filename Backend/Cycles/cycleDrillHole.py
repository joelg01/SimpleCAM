import numpy as np
from PySide6.QtGui import QPen, QColor, QBrush, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cycle import Cycle


class CycleDrillHole(Cycle):
    name = "Drill Hole"
    code = "Drill_Hole"
    _default_params = {
        "X": ["X Position", 0],
        "Y": ["Y Position", 0],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5]
    }

    def paint_xy(self, scene, highlight = False):
        tool_radius = 2.5 # hard code until tool is implemented
        x = self.params["X"][1]
        y = -self.params["Y"][1]
        transparency = self.helper.set_transparency(highlight)

        circle = scene.addEllipse(-tool_radius, -tool_radius, 2 * tool_radius, 2 * tool_radius)
        circle.setBrush(QBrush(QColor(180, 120, 255, transparency))) # light purple
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(3)
        circle.setPen(pen)
        circle.setPos(x, y)

        # cross at the hole center
        d = 1.5 * tool_radius
        scene.addLine(x - d, y, x + d, y, pen)
        scene.addLine(x, y - d, x, y + d, pen)

    def paint_xz(self, scene, highlight = False):
        tool_radius = 2.5 # hard code until tool is implemented
        x = self.params["X"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]

        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, 2 * tool_radius, stock_z)
        rect.setPos(x - tool_radius, z)
        rect.setBrush(QBrush(QColor(180, 120, 255, transparency))) # light purple

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        rect.setPen(pen)

        scene.addItem(rect)

    def shift(self, shift_x, shift_y, shift_z):
        self.params["X"][1] += shift_x
        self.params["Y"][1] += shift_y
        self.params["Z"][1] += shift_z

    def rotate(self, angle_deg, rotate_start):
        decimals = 4
        if not rotate_start:
            r = self.helper.create_rot_matrix(angle_deg)
            v = r.dot(np.array([self.params["X"][1], self.params["Y"][1]]))
            self.params["X"][1] = np.round(v[0], decimals)
            self.params["Y"][1] = np.round(v[1], decimals)
