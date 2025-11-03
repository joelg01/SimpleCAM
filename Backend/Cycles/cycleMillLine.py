import copy
import math
from pprint import pprint

import numpy as np
from PySide6.QtGui import QPen, QColor, QBrush
from PySide6.QtWidgets import QGraphicsItem

from Backend.cycle import Cycle
from Backend.cyclehelper import CycleHelper


class CycleMillLine(Cycle):
    name = "Mill Line"
    code = "Mill_Line"
    _default_params  = {
        "X_START": ["X Start Position", "0"],
        "Y_START": ["Y Start Position", "0"],
        "X_END": ["X End Position", "0"],
        "Y_END": ["Y End Position", "0"],
        "Z": ["Z Position", "5"],
        "STOCK_XY": ["Stock in XY", "10"],
        "STOCK_Z": ["Stock in Z", "5"]
    }

    def update_parameter (self, key, value):
        self.params[key][1] = value

    def paint(self, scene, highlight = False):
        x = self.helper.str_to_float(self.params["X_START"][1])
        y = -self.helper.str_to_float(self.params["Y_START"][1])
        x2 = self.helper.str_to_float(self.params["X_END"][1])
        y2 = -self.helper.str_to_float(self.params["Y_END"][1])
        stock_xy = -self.helper.str_to_float(self.params["STOCK_XY"][1])
        transparency = self.helper.set_transparency(highlight)
        brush = QBrush(QColor(39, 191, 36, transparency)) # light Green
        scene.paint_rectangle(x, y, x2, y2, stock_xy, brush)
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setWidth(1)
        scene.addLine(x, y, x2, y2, pen)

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