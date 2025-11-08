import copy

import numpy as np
from PySide6.QtGui import QPen, QColor, QBrush

from Backend.cycle import Cycle
from Backend.cyclehelper import CycleHelper


class CycleMillOpenRectPocket(Cycle):
    name = "Open Rect Pocket"
    code = "Mill_Open_Rect_Pocket"
    _default_params = {
        "X_START": ["X Start Position", 0],
        "Y_START": ["Y Start Position", 0],
        "X_END": ["X End Position", 0],
        "Y_END": ["Y End Position", 0],
        "Z": ["Z Position", 5],
        "CORNER_RADIUS": ["Corner Radius", 5],
        "STOCK_XY": ["Stock in XY", 10],
        "STOCK_Z": ["Stock in Z", 10]
    }
    def paint(self, scene, highlight = False):
        helper  = CycleHelper()
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        r = self.params["CORNER_RADIUS"][1]
        stock_xy = -self.params["STOCK_XY"][1]
        transparency = helper.set_transparency(highlight)
        brush = QBrush(QColor(255, 241, 38, transparency)) #yellow
        scene.paint_rectangle(x, y, x2, y2, stock_xy, brush, r)
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setCosmetic(True)
        pen.setWidth(3)
        scene.addLine(x, y, x2, y2, pen)
        aa = np.atan2(y2 - y, x2 - x)  + np.deg2rad(90)
        dx = np.cos(aa) * stock_xy
        dy = np.sin(aa) * stock_xy
        scene.addLine(x, y, x + dx, y + dy, pen)
        scene.addLine(x2, y2, x2 + dx, y2 + dy, pen)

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
        self.params["X_START"][1] = np.round(v_start[0],decimals)
        self.params["Y_START"][1] = np.round(v_start[1], decimals)
        self.params["X_END"][1] = np.round(v_end[0], decimals)
        self.params["Y_END"][1] = np.round(v_end[1], decimals)