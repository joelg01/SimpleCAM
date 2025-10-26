import math

import numpy as np
from PySide6.QtGui import QBrush, QColor, QPen, QPainter
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene
from PySide6.QtCore import Qt
from Backend.helper import Helper
from Frontend.CustomElements.visualizationScene import VisualizationScene


from PySide6.QtWidgets import QGraphicsView
from PySide6.QtGui import QBrush, QColor

class VisualizationView(QGraphicsView):
    def __init__(self, scene_class, grid_step=10):
        super().__init__()

        # --- Scene setup ---
        self.scene = scene_class(grid_step=grid_step)
        self.setScene(self.scene)

        # --- View setup ---
        self._zoom = 1.0
        self.setRenderHint(QPainter.Antialiasing)

        # Enable panning
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.viewport().setCursor(Qt.OpenHandCursor)

    # --- Mouse-centered zoom ---
    def wheelEvent(self, event):
        factor = 1.25 if event.angleDelta().y() > 0 else 0.8
        new_zoom = self._zoom * factor

        if 0.1 <= new_zoom <= 10:
            self._zoom = new_zoom
            self.scale(factor, factor)

    # --- Change cursor on drag ---
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.viewport().setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self.viewport().setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(event)

    def update_visu(self, handler):
        self.scene.clear()
        self.scene.draw_background()
        cycles = handler.get_active_program().cycle_array
        for cycle in cycles:
            cycle.paint(self.scene)
        self.viewport().update()

    def paint_rectangle(self, x, y, x2, y2, stock_xy):
        lx = x2-x
        ly = y2-y
        l = math.sqrt(lx**2 + ly**2)
        aa = np.rad2deg(math.atan2(ly, lx))
        rect = self.scene.addRect(0, 0, l, stock_xy)
        brush = QBrush(QColor(0, 0, 255, 128))
        rect.setBrush(brush)
        rect.setPos(x, y)
        rect.setRotation(aa)







