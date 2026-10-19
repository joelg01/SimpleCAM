import numpy as np
from PySide6.QtGui import QPen, QColor, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cycle import Cycle


class CycleMillSlot(Cycle):
    name = "Mill Slot"
    code = "Mill_Slot"
    _default_params = {
        "X_START": ["X Start Position", 0],
        "Y_START": ["Y Start Position", 0],
        "X_END": ["X End Position", 10],
        "Y_END": ["Y End Position", 0],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5]
    }

    def paint_xy(self, scene, highlight = False):
        tool_radius = 2.5 # hard code until tool is implemented
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        transparency = self.helper.set_transparency(highlight)

        # slot = line with the tool diameter as width and round ends
        slot_pen = QPen(QColor(255, 140, 38, transparency)) # orange
        slot_pen.setWidthF(2 * tool_radius)
        slot_pen.setCapStyle(Qt.RoundCap)
        scene.addLine(x, y, x2, y2, slot_pen)

        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setCosmetic(True)
        pen.setWidth(3)
        scene.addLine(x, y, x2, y2, pen)
        dir = np.array([x2 - x, y2 - y])
        length = np.linalg.norm(dir)
        if length > 0:
            dir = dir / length
            perp = np.array([dir[1], -dir[0]])
            scene.addLine(x2, y2, x2 + perp[0] - 2 * dir[0], y2 + perp[1] - 2 * dir[1], pen)
            scene.addLine(x2, y2, x2 - perp[0] - 2 * dir[0], y2 - perp[1] - 2 * dir[1], pen)

    def paint_xz(self, scene, highlight = False):
        tool_radius = 2.5 # hard code until tool is implemented
        x = self.params["X_START"][1]
        x2 = self.params["X_END"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        x_min = min(x, x2) - tool_radius
        x_max = max(x, x2) + tool_radius

        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, x_max - x_min, stock_z)
        rect.setPos(x_min, z)
        rect.setBrush(QColor(255, 140, 38, transparency)) # orange

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        rect.setPen(pen)

        scene.addItem(rect)

    def shift(self, shift_x, shift_y, shift_z):
        self.params["X_START"][1] += shift_x
        self.params["Y_START"][1] += shift_y
        self.params["X_END"][1] += shift_x
        self.params["Y_END"][1] += shift_y
        self.params["Z"][1] += shift_z

    def rotate(self, angle_deg, rotate_start):
        decimals = 4
        r = self.helper.create_rot_matrix(angle_deg)
        v_start = np.array([self.params["X_START"][1], self.params["Y_START"][1]])
        v_end = np.array([self.params["X_END"][1], self.params["Y_END"][1]])
        if rotate_start:
            v_start_end = v_end - v_start
            v_start_end_rot = r.dot(v_start_end)
            v_end = v_start + v_start_end_rot
        else:
            v_start = r.dot(v_start)
            v_end = r.dot(v_end)
        self.params["X_START"][1] = np.round(v_start[0], decimals)
        self.params["Y_START"][1] = np.round(v_start[1], decimals)
        self.params["X_END"][1] = np.round(v_end[0], decimals)
        self.params["Y_END"][1] = np.round(v_end[1], decimals)
