import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from Backend.sketch import Area, Dim, Line, Point, Text
from Frontend.colors import Colors

MARGIN = 6 # px around the sketch
ARROW = 5 # px, length of an arrowhead
STOCK = QColor(150, 160, 175) # gray like the stock in the views
CUT = QColor(255, 255, 255, 150)
DRAWING = QColor(30, 45, 60)
DIM = QColor(30, 45, 60, 110) # dimensions without focus, faint
WALL = QColor(255, 0, 0) # the finished wall, red like the views
HIGHLIGHT = QColor(255, 110, 0) # the parameter with focus
HIGHLIGHT_AREA = QColor(255, 110, 0, 90)
FADE = QColor(Colors.background_light)
FADE.setAlpha(150) # over the picture of the value that isn't selected


class SketchView(QWidget):
    """
    Draws a schematic picture of a cycle (Backend/sketch.py) fitted into the widget.
    The elements of the parameter with focus are drawn orange. Of two pictures for the values of a checkbox the one
    of the current value is framed orange (selected True) and the other one faded (selected False).
    """
    def __init__(self):
        super().__init__()
        self.elements = []
        self.key = None
        self.selected = None

    def set_sketch(self, elements, key = None, selected = None):
        self.elements = elements or []
        self.key = key
        self.selected = selected
        self.update()

    def highlighted(self, element):
        return self.key is not None and self.key in element.keys

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(Colors.background_light))
        painter.drawRoundedRect(QRectF(self.rect()), 4, 4)
        if not self.elements:
            return
        self.fit()
        for element in self.elements:
            if isinstance(element, Area):
                self.paint_area(painter, element)
        for element in self.elements:
            if isinstance(element, Line):
                self.paint_line(painter, element)
            elif isinstance(element, Dim):
                self.paint_dim(painter, element)
        for element in self.elements:
            if isinstance(element, Point):
                self.paint_point(painter, element)
            elif isinstance(element, Text):
                painter.setFont(self.small_font())
                painter.setPen(DRAWING)
                metrics = painter.fontMetrics()
                rect = QRectF(0, 0, self.text_width(metrics, element.text), metrics.height())
                rect.moveCenter(self.to_px(element.p))
                painter.drawText(rect, Qt.AlignCenter, element.text)
        if self.selected is False:
            painter.setPen(Qt.NoPen)
            painter.setBrush(FADE)
            painter.drawRoundedRect(QRectF(self.rect()), 4, 4)
        elif self.selected:
            painter.setPen(QPen(HIGHLIGHT, 3))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5), 4, 4)

    ####################################################################################################################
    # placement

    def dim_points(self, dim):
        # the dimension line, moved by its offset to the left of a → b
        a, b = np.array(dim.a, float), np.array(dim.b, float)
        direction = b - a
        length = np.hypot(*direction)
        normal = np.array([-direction[1], direction[0]]) / length if length else np.zeros(2)
        return a + normal * dim.offset, b + normal * dim.offset

    def fit(self):
        # scale and center so that every element fits, Y up
        points = []
        for element in self.elements:
            if isinstance(element, (Area, Line)):
                points += element.points
            elif isinstance(element, Dim):
                points += [element.a, element.b, *self.dim_points(element)]
            else:
                points.append(element.p)
        points = np.array(points, float)
        low, high = points.min(axis=0), points.max(axis=0)
        # texts have a size in px, not in sketch units: widen the bounds by it at the scale found, a few times
        # because the wider bounds make the scale smaller
        metrics = QFontMetrics(self.small_font())
        texts = [(np.array(element.p, float), np.array([self.text_width(metrics, element.text), metrics.height()]) / 2)
                 for element in self.elements if isinstance(element, Text)]
        text_low, text_high = low, high
        for _ in range(4):
            size = np.maximum(text_high - text_low, 1e-6)
            self.scale = min((self.width() - 2 * MARGIN) / size[0], (self.height() - 2 * MARGIN) / size[1])
            text_low = np.min([low] + [p - half / self.scale for p, half in texts], axis=0)
            text_high = np.max([high] + [p + half / self.scale for p, half in texts], axis=0)
        self.center = (text_low + text_high) / 2

    @staticmethod
    def text_width(metrics, text):
        return metrics.horizontalAdvance(text) + 4

    def to_px(self, p):
        return QPointF(self.width() / 2 + (p[0] - self.center[0]) * self.scale,
                       self.height() / 2 - (p[1] - self.center[1]) * self.scale)

    def polygon(self, points):
        return QPolygonF([self.to_px(p) for p in points])

    ####################################################################################################################
    # elements

    def paint_area(self, painter, area):
        if self.highlighted(area):
            color = HIGHLIGHT_AREA
        else:
            color = STOCK if area.kind == "stock" else CUT
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(self.polygon(area.points))

    def pen(self, color, width, style = Qt.SolidLine):
        pen = QPen(color, width, style)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        return pen

    def paint_line(self, painter, line):
        styles = {"wall": (WALL, 2, Qt.SolidLine), "edge": (DRAWING, 1, Qt.SolidLine),
                  "path": (DRAWING, 1, Qt.DashLine), "dim": (DIM, 1, Qt.SolidLine),
                  "axis": (DIM, 1, Qt.DashDotLine)}
        color, width, style = styles[line.kind]
        if self.highlighted(line):
            color, width = HIGHLIGHT, width + 1.5
        painter.setPen(self.pen(color, width, style))
        painter.setBrush(Qt.NoBrush)
        polygon = self.polygon(line.points)
        painter.drawPolyline(polygon)
        if line.arrow and len(polygon) > 1:
            self.paint_arrow(painter, polygon[-2], polygon[-1], color)

    def paint_dim(self, painter, dim):
        highlight = self.highlighted(dim)
        color = HIGHLIGHT if highlight else DIM
        a, b = self.dim_points(dim)
        a_px, b_px = self.to_px(a), self.to_px(b)
        painter.setPen(self.pen(color, 1.5 if highlight else 1))
        painter.setBrush(Qt.NoBrush)
        if dim.offset:
            painter.drawLine(self.to_px(dim.a), a_px)
            painter.drawLine(self.to_px(dim.b), b_px)
        painter.drawLine(a_px, b_px)
        self.paint_arrow(painter, b_px, a_px, color)
        self.paint_arrow(painter, a_px, b_px, color)

    def paint_arrow(self, painter, start, tip, color):
        # filled arrowhead at tip, pointing away from start
        direction = np.array([tip.x() - start.x(), tip.y() - start.y()])
        length = np.hypot(*direction)
        if length < 1e-6:
            return
        back = -direction / length * ARROW
        side = np.array([-back[1], back[0]]) * 0.45
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawPolygon(QPolygonF([tip, tip + QPointF(*(back + side)), tip + QPointF(*(back - side))]))

    def paint_point(self, painter, point):
        highlight = self.highlighted(point)
        center = self.to_px(point.p)
        radius = 3.5 if highlight else 2.5
        painter.setPen(Qt.NoPen)
        painter.setBrush(HIGHLIGHT if highlight else DRAWING)
        painter.drawEllipse(center, radius, radius)

    def small_font(self):
        font = QFont(self.font())
        font.setPixelSize(10)
        return font
