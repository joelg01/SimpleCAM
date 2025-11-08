from PySide6.QtCore import QRectF
from PySide6.QtGui import QPainterPath, QBrush, QPen, Qt, QColor
from PySide6.QtWidgets import QGraphicsItem


class RoundedRectItem(QGraphicsItem):
    def __init__(self, width, height, radius=2.5, corners=("top-left", "top-right"), brush=QBrush(QColor(0, 0, 255, 50))):
        super().__init__()
        self.width = width
        self.height = height
        self.radius = radius
        self.corners = corners  # corners to round
        self.brush = brush

    def boundingRect(self):
        return QRectF(0, 0, self.width, self.height)

    def paint(self, painter, option, widget=None):
        path = QPainterPath()

        r = self.radius
        w, h = self.width, self.height
        c = self.corners

        # Start from top-left corner
        path.moveTo(0 if "top-left" not in c else r, 0)

        # Top edge
        if "top-right" in c:
            path.lineTo(w - r, 0)
            path.quadTo(w, 0, w, - r)
        else:
            path.lineTo(w, 0)

        # Right edge
        path.lineTo(w, h - (- r if "bottom-right" in c else 0))

        # Bottom-right corner
        if "bottom-right" in c:
            path.quadTo(w, h, w - r, h)
        else:
            path.lineTo(w, h)

        # Bottom edge
        path.lineTo((r if "bottom-left" in c else 0), h)

        # Bottom-left corner
        if "bottom-left" in c:
            path.quadTo(0, h, 0, h + r)
        else:
            path.lineTo(0, h)

        # Left edge + Top-left corner
        path.lineTo(0, (- r if "top-left" in c else 0))
        if "top-left" in c:
            path.quadTo(0, 0, r, 0)

        painter.setBrush(self.brush)
        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        painter.setPen(pen)
        painter.drawPath(path)
