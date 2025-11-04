import math

import numpy as np
from PySide6.QtGui import QBrush, QColor, QPen, QPainter
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene
from PySide6.QtCore import Qt
from Backend.cyclehelper import CycleHelper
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
        self._zoom = 2.0
        self.setRenderHint(QPainter.Antialiasing)

        # Enable panning
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.viewport().setCursor(Qt.OpenHandCursor)

    # --- Mouse-centered zoom ---
    def wheelEvent(self, event):
        factor = 1.25 if event.angleDelta().y() > 0 else 0.8
        new_zoom = self._zoom * factor

        if 1 <= new_zoom <= 50:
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
        cycles = handler.get_active_program().program_array
        if len(cycles) == 0:
            return
        for i in range(handler.active_cycle_index + 1):
            if i == handler.active_cycle_index:
                cycles[i].paint(self.scene, True)
            else:
                cycles[i].paint(self.scene)
        self.viewport().update()




