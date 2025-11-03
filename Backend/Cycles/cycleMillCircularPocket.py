import copy

from PySide6.QtGui import QBrush, QColor

from Backend.cycle import Cycle
from Backend.cyclehelper import CycleHelper


class CycleMillCircularPocket(Cycle):
    name = "Circular Pocket"
    code = "Mill_Circular_Pocket"
    _default_params = {
        "X_START": ["X Middle Position", "0"],
        "Y_START": ["Y Middle Position", "0"],
        "DIAMETER": ["Diameter", "0"],
        "Z": ["Z Position", "5"],
        "STOCK_Z": ["Stock in Z", "5"],
        "HELIX_RATIO": ["Helix Ratio", "0.6"]
    }
    def paint(self, scene, highlight = False):
        helper  = CycleHelper()
        x = helper.str_to_float(self.params["X_START"][1])
        y = -helper.str_to_float(self.params["Y_START"][1])
        d = helper.str_to_float(self.params["DIAMETER"][1])
        transparency = helper.set_transparency(highlight)
        circle = scene.addEllipse(-0.5 * d,-0.5 * d, d, d)
        brush = QBrush(QColor(38, 255, 202, transparency)) #Bright Turquoise
        circle.setBrush(brush)
        circle.setPos(x, y)

    def shift(self, shift_x, shift_y, shift_z):
        x = self.helper.str_to_float(self.params["X_START"][1])
        y = self.helper.str_to_float(self.params["Y_START"][1])
        z = self.helper.str_to_float((self.params["Z"][1]))
        x += shift_x
        y += shift_y
        z += shift_z
        self.params["X_START"][1] = str(x)
        self.params["Y_START"][1] = str(y)
        self.params["Z"][1] = str(z)