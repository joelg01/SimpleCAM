import numpy as np
from PySide6.QtGui import QPen, QColor, QBrush, QPainterPath, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cycle import Cycle


class CycleMillCircularStem(Cycle):
    name = "Circular Stem"
    code = "Mill_Circular_Stem"
    _default_params = {
        "X_START": ["X Middle Position", 0],
        "Y_START": ["Y Middle Position", 0],
        "DIAMETER": ["Stem Diameter", 10],
        "Z": ["Z Position", 5],
        "STOCK_XY": ["Stock in XY", 5],
        "STOCK_Z": ["Stock in Z", 5]
    }

    def paint_xy(self, scene, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        r_stem = self.params["DIAMETER"][1] / 2
        r_out = r_stem + self.params["STOCK_XY"][1]
        transparency = self.helper.set_transparency(highlight)

        # removed material: ring between the stem and the outer stock
        ring = QPainterPath()
        ring.addEllipse(x - r_out, y - r_out, 2 * r_out, 2 * r_out)
        ring.addEllipse(x - r_stem, y - r_stem, 2 * r_stem, 2 * r_stem)
        ring_item = scene.addPath(ring)
        ring_item.setBrush(QBrush(QColor(38, 160, 255, transparency))) # light blue
        ring_pen = QPen(Qt.black)
        ring_pen.setCosmetic(True)
        ring_item.setPen(ring_pen)

        # stem contour
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(3)
        scene.addEllipse(x - r_stem, y - r_stem, 2 * r_stem, 2 * r_stem, pen)

    def paint_xz(self, scene, highlight = False):
        x = self.params["X_START"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        r_stem = self.params["DIAMETER"][1] / 2
        stock_xy = self.params["STOCK_XY"][1]
        transparency = self.helper.set_transparency(highlight)

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        # removed material on both sides of the stem
        for x_left in (x - r_stem - stock_xy, x + r_stem):
            rect = QGraphicsRectItem(0, 0, stock_xy, stock_z)
            rect.setPos(x_left, z)
            rect.setBrush(QBrush(QColor(38, 160, 255, transparency))) # light blue
            rect.setPen(pen)
            scene.addItem(rect)

    def shift(self, shift_x, shift_y, shift_z):
        self.params["X_START"][1] += shift_x
        self.params["Y_START"][1] += shift_y
        self.params["Z"][1] += shift_z

    def rotate(self, angle_deg, rotate_start):
        decimals = 4
        if not rotate_start:
            r = self.helper.create_rot_matrix(angle_deg)
            v_start = r.dot(np.array([self.params["X_START"][1], self.params["Y_START"][1]]))
            self.params["X_START"][1] = np.round(v_start[0], decimals)
            self.params["Y_START"][1] = np.round(v_start[1], decimals)
