import copy

import numpy as np
from PySide6.QtGui import QPen, QColor, QBrush

from Backend.cycle import Cycle
from Backend.helper import Helper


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
        helper  = Helper()
        x = helper.str_to_float(self.params["X_START"][1])
        y = -helper.str_to_float(self.params["Y_START"][1])
        x2 = helper.str_to_float(self.params["X_END"][1])
        y2 = -helper.str_to_float(self.params["Y_END"][1])
        stock_xy = -helper.str_to_float(self.params["STOCK_XY"][1])
        if highlight:
            transparency = 255
        else:
            transparency = 50
        brush = QBrush(QColor(0, 255, 0, transparency))
        scene.paint_rectangle(x, y, x2, y2, stock_xy, brush)
        pen = QPen(QColor(255, 0, 0))  # red line
        scene.addLine(x, y, x2, y2, pen)
        aa = np.atan2(y2 - y, x2 - x)  + np.deg2rad(90)
        dx = np.cos(aa) * stock_xy
        dy = np.sin(aa) * stock_xy
        scene.addLine(x, y, x + dx, y + dy, pen)
        scene.addLine(x2, y2, x2 + dx, y2 + dy, pen)

