import math

import numpy as np
from PySide6.QtGui import QBrush, QColor, QPen
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene
from PySide6.QtCore import Qt
from Backend.helper import Helper
from Frontend.CustomElements.visualizationScene import VisualizationScene


class VisualizationView(QGraphicsView):
    def __init__(self):
        super().__init__()
        self.flip_y = True
        self.scene = VisualizationScene(grid_step=20)
        self.setScene(self.scene)

        self.scene.setBackgroundBrush(QBrush(QColor(0, 0, 255, 128)))
        rect = self.scene.addRect(0, 0, 200, 50)
        brush = QBrush(QColor(255, 0, 0, 128))

        rect.setBrush(brush)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_transform()

    def _update_transform(self):
        # Reset transform first so we don't accumulate scales/translations
        self.resetTransform()

        vw = self.viewport().width()
        vh = self.viewport().height()

        # Make scene rect cover the view area but centered at (0,0)
        # (Scene coordinates will range: x in [-vw/2, +vw/2], y in [-vh/2, +vh/2])
        self.scene.setSceneRect(-vw/2, -vh/2, vw, vh)

        # Build transform so that scene (0,0) maps to the view center.
        # Using translate moves the origin, scale(1, -1) flips Y if requested.
        transform = self.transform()  # start with identity (after resetTransform)
        # We want scene-coordinates to map so that (0,0) is at viewport center.
        # Achieve by translating the view coordinate system by +vw/2, +vh/2.
        transform.translate(vw/2, vh/2)
        transform.scale(1, -1)
        self.setTransform(transform)

    def update_visu(self, handler):
        self.scene.clear()
        cycles = handler.get_active_program().cycle_array
        for cycle in cycles:
            if cycle.code == "Mill_Line":
                self.paint_mill_line(cycle)


    def paint_mill_line(self, cycle):
        helper  = Helper()
        x = helper.str_to_float(cycle.params["X_START"][1])
        y = helper.str_to_float(cycle.params["Y_START"][1])
        x2 = helper.str_to_float(cycle.params["X_END"][1])
        y2 = helper.str_to_float(cycle.params["Y_END"][1])
        lx = x2-x
        ly = y2-y
        l = math.sqrt(lx**2 + ly**2)
        aa = np.rad2deg(math.atan2(ly, lx))
        stock_xy = helper.str_to_float(cycle.params["STOCK_XY"][1])
        rect = self.scene.addRect(0, 0, l, stock_xy)
        brush = QBrush(QColor(0, 0, 255, 128))
        rect.setBrush(brush)
        rect.setPos(x, y)
        rect.setRotation(aa)
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setWidth(2)

        line_item = self.scene.addLine(x, y, x2, y2, pen)




