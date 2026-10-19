import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPen, QColor, QBrush, QPolygonF, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cycle import Cycle


class CycleMillHexagonalPocket(Cycle):
    name = "Hexagonal Pocket"
    code = "Mill_Hexagonal_Pocket"
    _default_params = {
        "X_START": ["X Middle Position", 0],
        "Y_START": ["Y Middle Position", 0],
        "WIDTH": ["Hex Size (SW)", 10],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5],
        "HELIX_RATIO": ["Helix Ratio", 0.6]
    }

    def corner_radius(self):
        # the macro mills the hexagon with flats at top and bottom (Y) and corners on the X axis
        return self.params["WIDTH"][1] / 2 / 0.866025

    def paint_xy(self, scene, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        r = self.params["WIDTH"][1] / 2 # distance center to flat
        s = self.corner_radius()        # distance center to corner
        transparency = self.helper.set_transparency(highlight)

        hexagon = QPolygonF([
            QPointF(x + s / 2, y + r),
            QPointF(x - s / 2, y + r),
            QPointF(x - s, y),
            QPointF(x - s / 2, y - r),
            QPointF(x + s / 2, y - r),
            QPointF(x + s, y)
        ])
        item = scene.addPolygon(hexagon)
        item.setBrush(QBrush(QColor(255, 90, 160, transparency))) # pink
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(3)
        item.setPen(pen)

    def paint_xz(self, scene, highlight = False):
        x = self.params["X_START"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        s = self.corner_radius()
        transparency = self.helper.set_transparency(highlight)

        rect = QGraphicsRectItem(0, 0, 2 * s, stock_z)
        rect.setPos(x - s, z)
        rect.setBrush(QBrush(QColor(255, 90, 160, transparency))) # pink

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        rect.setPen(pen)

        scene.addItem(rect)

    def shift(self, shift_x, shift_y, shift_z):
        self.params["X_START"][1] += shift_x
        self.params["Y_START"][1] += shift_y
        self.params["Z"][1] += shift_z

    def rotate(self, angle_deg, rotate_start):
        # only the center moves, the macro has a fixed hexagon orientation
        decimals = 4
        if not rotate_start:
            r = self.helper.create_rot_matrix(angle_deg)
            v_start = r.dot(np.array([self.params["X_START"][1], self.params["Y_START"][1]]))
            self.params["X_START"][1] = np.round(v_start[0], decimals)
            self.params["Y_START"][1] = np.round(v_start[1], decimals)
