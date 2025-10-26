import copy

from PySide6.QtGui import QBrush, QColor

from Backend.cycle import Cycle
from Backend.helper import Helper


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
    def __init__(self):
        super().__init__()
        self.params = copy.deepcopy(self._default_params)

    def paint(self, scene):
        helper  = Helper()
        x = helper.str_to_float(self.params["X_START"][1])
        y = -helper.str_to_float(self.params["Y_START"][1])
        d = helper.str_to_float(self.params["DIAMETER"][1])
        circle = scene.addEllipse(-0.5 * d,-0.5 * d, d, d)
        brush = QBrush(QColor(0, 0, 255, 128))
        circle.setBrush(brush)
        circle.setPos(x, y)

