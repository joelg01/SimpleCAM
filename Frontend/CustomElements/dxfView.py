import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsItem

from Frontend.CustomElements.XYVisualizationScene import XYVisualizationScene
from Frontend.CustomElements.visualizationView import VisualizationView


PICK_DISTANCE = 8 # pixels between the mouse and an element that still select it
MARK_DISTANCE = 12 # the same for corners and center points
MIN_SCALE, MAX_SCALE = 0.05, 500 # pixels per mm
MIN_GRID = 8 # pixels between two grid lines, below that the grid gets coarser
ELEMENT_COLOR = QColor(40, 40, 40)
PATH_COLOR = QColor(255, 0, 0)
MARK_COLOR = QColor(11, 70, 165)


class DxfView(VisualizationView):
    """Shows the elements of a drawing and the selected path, with its start point and direction."""
    elementClicked = Signal(int, bool) # index of the element (-1: none), with Ctrl
    markClicked = Signal(int) # index of the corner or center point

    def __init__(self):
        super().__init__(XYVisualizationScene)
        self.lines = {} # index: points of the element, Y not flipped
        self.marks = None # [(point, center)] while a click chooses one of them instead of an element

    def scaleView(self, factor):
        if MIN_SCALE <= self.transform().m11() * factor <= MAX_SCALE:
            self.scale(factor, factor)
            self.update_grid()

    def update_grid(self):
        step = 10
        while step * self.transform().m11() < MIN_GRID:
            step *= 10
        self.scene.grid_step = step
        self.viewport().update()

    def fit(self, low, high):
        width, height = high - low
        margin = max(width, height, 1.0) * 0.1
        self._centered = True # don't go back to the origin when the view is shown
        self.fitInView(QRectF(low[0] - margin, -high[1] - margin, width + 2 * margin, height + 2 * margin),
                       Qt.KeepAspectRatio)
        scale = self.transform().m11()
        allowed = min(max(scale, MIN_SCALE), MAX_SCALE)
        self.scale(allowed / scale, allowed / scale)
        self.update_grid()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        position = event.position().toPoint()
        if event.button() != Qt.LeftButton or (position - self._press_pos).manhattanLength() > 4:
            return # panned
        point = self.mapToScene(position)
        point = np.array([point.x(), -point.y()])
        if self.marks is not None:
            distances = [np.linalg.norm(mark - point) for mark, _ in self.marks]
            if distances and min(distances) < MARK_DISTANCE / self.transform().m11():
                self.markClicked.emit(int(np.argmin(distances)))
            return
        index = self.element_at(point)
        self.elementClicked.emit(index, bool(event.modifiers() & Qt.ControlModifier))

    def element_at(self, point):
        best, best_distance = -1, PICK_DISTANCE / self.transform().m11()
        for index, points in self.lines.items():
            start, step = points[:-1], np.diff(points, axis=0)
            along = np.sum((point - start) * step, axis=1) / np.maximum(np.sum(step ** 2, axis=1), 1e-12)
            nearest = start + np.clip(along, 0, 1)[:, None] * step
            distance = np.linalg.norm(nearest - point, axis=1).min()
            if distance < best_distance:
                best, best_distance = index, distance
        return best

    def show_drawing(self, lines, selected, path, marks = None):
        # lines: {index: points}, path: points of the selected path or None,
        # marks: [(point, center)] to choose one of them, corners are shown as squares, centers as circles with a cross
        self.lines = lines
        self.marks = marks
        self.scene.clear()
        for index, points in lines.items():
            if index in selected:
                self.add_line(points, PATH_COLOR, 3)
            else:
                self.add_line(points, ELEMENT_COLOR, 1)
        for point, center in marks or []:
            shape = QPainterPath()
            if center:
                shape.addEllipse(-5, -5, 10, 10)
                for dx, dy in ((8, 0), (0, 8)):
                    shape.moveTo(-dx, -dy)
                    shape.lineTo(dx, dy)
            else:
                shape.addRect(-4, -4, 8, 8)
            mark = self.scene.addPath(shape, QPen(MARK_COLOR, 1.5))
            mark.setZValue(1) # above the path
            self.place(mark, point)
        if path is None:
            return
        # arrows in the direction of the path
        steps = np.diff(path, axis=0)
        lengths = np.linalg.norm(steps, axis=1)
        steps, lengths, ends = steps[lengths > 0], lengths[lengths > 0], path[1:][lengths > 0]
        reached = np.cumsum(lengths)
        for part in (0.25, 0.75):
            index = min(int(np.searchsorted(reached, part * reached[-1])), len(steps) - 1)
            position = ends[index] - steps[index] * (reached[index] - part * reached[-1]) / lengths[index]
            arrow = self.scene.addPolygon(QPolygonF([QPointF(9, 0), QPointF(-7, 7), QPointF(-7, -7)]),
                                          QPen(Qt.NoPen), QBrush(PATH_COLOR))
            arrow.setRotation(np.rad2deg(np.arctan2(-steps[index][1], steps[index][0])))
            self.place(arrow, position)
        self.place(self.scene.addEllipse(-6, -6, 12, 12, QPen(Qt.white), QBrush(PATH_COLOR)), path[0])

    def add_line(self, points, color, width):
        line = QPainterPath(QPointF(points[0][0], -points[0][1]))
        for x, y in points[1:]:
            line.lineTo(x, -y)
        pen = QPen(color)
        pen.setCosmetic(True)
        pen.setWidth(width)
        self.scene.addPath(line, pen)

    def place(self, item, point):
        item.setFlag(QGraphicsItem.ItemIgnoresTransformations) # same size at every zoom
        item.setPos(point[0], -point[1])
