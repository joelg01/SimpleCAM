from PySide6.QtGui import QPen, Qt
from PySide6.QtWidgets import QGraphicsScene


class VisualizationScene(QGraphicsScene):
    def __init__(self, grid_step=50, parent=None):
        super().__init__(parent)
        self.grid_step = grid_step

    def drawBackground(self, painter, rect):
        # rect is the exposed area in scene coordinates
        pen_light = QPen(Qt.lightGray)
        pen_light.setWidth(0)
        pen_axis = QPen(Qt.black)
        pen_axis.setWidth(0)

        left = int(rect.left()) - (int(rect.left()) % self.grid_step) - self.grid_step
        right = int(rect.right()) + self.grid_step
        top = int(rect.top()) - (int(rect.top()) % self.grid_step) - self.grid_step
        bottom = int(rect.bottom()) + self.grid_step

        # draw grid
        painter.setPen(pen_light)
        x = left
        while x <= right:
            painter.drawLine(x, top, x, bottom)
            x += self.grid_step

        y = top
        while y <= bottom:
            painter.drawLine(left, y, right, y)
            y += self.grid_step

        # draw axes (thicker)
        painter.setPen(pen_axis)
        painter.drawLine(left, 0, right, 0)   # X axis
        painter.drawLine(0, top, 0, bottom)   # Y axis