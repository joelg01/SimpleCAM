import numpy as np
from PySide6.QtGui import QPen, Qt, QColor, QBrush
from PySide6.QtWidgets import QGraphicsScene

from Frontend.CustomElements.roundedRectangleItem import RoundedRectItem


class XYVisualizationScene(QGraphicsScene):
    Axes = "xy"
    def __init__(self, grid_step=20):
        super().__init__()
        self.grid_step = grid_step
        self.setSceneRect(-200 , -200, 400, 400)

    def draw_background(self):
        pen = QPen(QColor(200, 200, 200))
        pen.setCosmetic(True) # same width at every zoom
        pen.setWidthF(0.75) # thinner than 1 px, so the dense grid stays light when zoomed out

        for x in range(int(self.sceneRect().left()), int(self.sceneRect().right()), self.grid_step):
            self.addLine(x, self.sceneRect().top(), x, self.sceneRect().bottom(), pen)
        for y in range(int(self.sceneRect().top()), int(self.sceneRect().bottom()), self.grid_step):
            self.addLine(self.sceneRect().left(), y, self.sceneRect().right(), y, pen)
        # X-axis (horizontal)
        axis_pen = QPen(Qt.black)
        axis_pen.setWidth(0.5)
        self.addLine(self.sceneRect().left(), 0, self.sceneRect().right(), 0, axis_pen)

        # Y-axis (vertical)
        self.addLine(0, self.sceneRect().top(), 0, self.sceneRect().bottom(), axis_pen)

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