import copy
import math

import numpy as np
from PySide6.QtGui import QPen, QColor, QBrush
from PySide6.QtWidgets import QGraphicsItem

from Backend.cycle import Cycle
from Backend.helper import Helper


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
    def __init__(self):
        super().__init__()
        self.params = copy.deepcopy(self._default_params)

    def create_gcode(self):
        gcode  = self.code
        for key in self.params.keys():
            gcode += " " + key + self.params[key][1]
        print(gcode)
        return  gcode

    def update_parameter (self, key, value):
        self.params[key][1] = value

    def paint(self, scene):
        helper  = Helper()
        x = helper.str_to_float(self.params["X_START"][1])
        y = -helper.str_to_float(self.params["Y_START"][1])
        x2 = helper.str_to_float(self.params["X_END"][1])
        y2 = -helper.str_to_float(self.params["Y_END"][1])
        stock_xy = -helper.str_to_float(self.params["STOCK_XY"][1])
        lx = x2-x
        ly = y2-y
        l = np.sqrt(lx**2 + ly**2)
        aa = np.rad2deg(math.atan2(ly, lx))
        rect = scene.addRect(0, 0, l, stock_xy)
        brush = QBrush(QColor(0, 0, 255, 128))
        rect.setBrush(brush)
        rect.setPos(x, y)
        rect.setRotation(aa)
        scene.paint_rectangle(x, y, x2, y2, stock_xy)
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setWidth(1)
        scene.addLine(x, y, x2, y2, pen)
