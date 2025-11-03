import copy

import numpy as np
from PySide6.QtGui import QPen, QColor, QBrush

from Backend.cycle import Cycle
from Backend.cyclehelper import CycleHelper


class CycleMillOpenRectPocket(Cycle):
    name = "Open Rect Pocket"
    code = "Mill_Open_Rect_Pocket"
    _default_params = {
        "X_START": ["X Start Position", "0"],
        "Y_START": ["Y Start Position", "0"],
        "X_END": ["X End Position", "0"],
        "Y_END": ["Y End Position", "0"],
        "Z": ["Z Position", "5"],
        "CORNER_RADIUS": ["Corner Radius", "5"],
        "STOCK_XY": ["Stock in XY", "10"],
        "STOCK_Z": ["Stock in Z", "5"]
    }
    def paint(self, scene, highlight = False):
        helper  = CycleHelper()
        x = helper.str_to_float(self.params["X_START"][1])
        y = -helper.str_to_float(self.params["Y_START"][1])
        x2 = helper.str_to_float(self.params["X_END"][1])
        y2 = -helper.str_to_float(self.params["Y_END"][1])
        stock_xy = -helper.str_to_float(self.params["STOCK_XY"][1])
        transparency = helper.set_transparency(highlight)
        brush = QBrush(QColor(255, 241, 38, transparency)) #yellow
        scene.paint_rectangle(x, y, x2, y2, stock_xy, brush)
        pen = QPen(QColor(255, 0, 0))  # red line
        scene.addLine(x, y, x2, y2, pen)
        aa = np.atan2(y2 - y, x2 - x)  + np.deg2rad(90)
        dx = np.cos(aa) * stock_xy
        dy = np.sin(aa) * stock_xy
        scene.addLine(x, y, x + dx, y + dy, pen)
        scene.addLine(x2, y2, x2 + dx, y2 + dy, pen)

    def shift(self, shift_x, shift_y, shift_z):
        x = self.helper.str_to_float(self.params["X_START"][1])
        y = self.helper.str_to_float(self.params["Y_START"][1])
        x2 = self.helper.str_to_float(self.params["X_END"][1])
        y2 = self.helper.str_to_float(self.params["Y_END"][1])
        z = self.helper.str_to_float((self.params["Z"][1]))
        x += shift_x
        y += shift_y
        x2 += shift_x
        y2 += shift_y
        z += shift_z
        self.params["X_START"][1] = str(x)
        self.params["Y_START"][1] = str(y)
        self.params["X_END"][1] = str(x2)
        self.params["Y_END"][1] = str(y2)
        self.params["Z"][1] = str(z)