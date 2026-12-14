import math

from PySide6.QtCore import QLineF, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsScene

from Frontend.colors import Colors


class GridScene(QGraphicsScene):
    """Scene with a grid and axes that fill whatever part of the scene the view shows."""
    SIZE = 10000 # the area that can be reached by panning, centered on the origin

    def __init__(self, grid_step=20):
        super().__init__()
        self.grid_step = grid_step
        self.setSceneRect(-self.SIZE / 2, -self.SIZE / 2, self.SIZE, self.SIZE)

    def drawBackground(self, painter, rect):
        # called with the area to repaint, so the grid never has to exist as items
        step = self.grid_step
        lines = []
        for x in range(math.floor(rect.left() / step) * step, math.ceil(rect.right()), step):
            lines.append(QLineF(x, rect.top(), x, rect.bottom()))
        for y in range(math.floor(rect.top() / step) * step, math.ceil(rect.bottom()), step):
            lines.append(QLineF(rect.left(), y, rect.right(), y))
        pen = QPen(QColor(Colors.grid))
        pen.setCosmetic(True) # same width at every zoom
        pen.setWidthF(0.75) # thinner than 1 px, so the dense grid stays light when zoomed out
        painter.setPen(pen)
        painter.drawLines(lines)

        axis_pen = QPen(QColor(Colors.axis))
        axis_pen.setCosmetic(True)
        painter.setPen(axis_pen)
        painter.drawLines([QLineF(rect.left(), 0, rect.right(), 0), QLineF(0, rect.top(), 0, rect.bottom())])
