from PySide6.QtGui import QBrush, QColor, QPen, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cycle import Cycle


class CycleMillCircularPocket(Cycle):
    name = "Circular Pocket"
    code = "Mill_Circular_Pocket"
    _default_params = {
        "X_START": ["X Middle Position", 0],
        "Y_START": ["Y Middle Position", 0],
        "DIAMETER": ["Diameter", 0],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5],
        "HELIX_RATIO": ["Helix Ratio", 0.6]
    }
    _points = [("X_START", "Y_START")]

    def paint_xy(self, scene, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        d = self.params["DIAMETER"][1]
        transparency = self.helper.set_transparency(highlight)
        circle = scene.addEllipse(-0.5 * d,-0.5 * d, d, d)
        brush = QBrush(QColor(38, 255, 202, transparency)) #Bright Turquoise
        pen  = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(3)
        circle.setPen(pen)
        circle.setBrush(brush)
        circle.setPos(x, y)

    def paint_xz(self, scene, highlight = False):
        x = self.params["X_START"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        d = self.params["DIAMETER"][1]
        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, d, stock_z)
        rect.setPos(x - 0.5 * d, z)

        brush = QBrush(QColor(38, 255, 202, transparency)) #Bright Turquoise
        rect.setBrush(brush)

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        rect.setPen(pen)

        scene.addItem(rect)
