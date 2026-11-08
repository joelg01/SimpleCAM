import numpy as np
from PySide6.QtGui import QColor, QBrush

from Frontend.CustomElements.gridScene import GridScene
from Frontend.CustomElements.roundedRectangleItem import RoundedRectItem


class XYVisualizationScene(GridScene):
    Axes = "xy"

    def paint_rectangle(self, x, y, x2, y2, stock_xy, brush = QBrush(QColor(0, 0, 255, 50)), radius = 2.5, corners = ("top-left", "top-right")):
        lx = x2-x
        ly = y2-y
        l = np.sqrt(lx**2 + ly**2)
        aa = np.rad2deg(np.atan2(ly, lx))
        #rect = self.addRect(0, 0, l, stock_xy)
        #rect.setBrush(brush)
        rect = RoundedRectItem(l, stock_xy, radius, corners, brush)
        self.addItem(rect)
        rect.setPos(x, y)
        rect.setRotation(aa)
