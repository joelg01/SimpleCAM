"""
Helpers for Cycle.paint_icon(): the symbol of a cycle in the cycle list, drawn with a QPainter into a box of
ICON_BOX x ICON_BOX (Y down). Frontend/CustomElements/cycleIcon.py turns it into an icon.
"""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen, QPolygonF

ICON_BOX = 16
CENTER = ICON_BOX / 2
OUTLINE = QColor(30, 45, 60)
WALL = QColor(255, 0, 0) # the finished wall, red like the views
FILL_ALPHA = 220 # like the highlighted cycle in the views


def pen(color, width = 1.2):
    result = QPen(color)
    result.setWidthF(width)
    result.setCapStyle(Qt.RoundCap)
    result.setJoinStyle(Qt.RoundJoin)
    return result


def area(painter, color, outline = WALL):
    # an area of the cycle color with an outline, the painter's next shape uses it
    painter.setBrush(QBrush(QColor(*color, FILL_ALPHA)))
    painter.setPen(pen(outline) if outline is not None else Qt.NoPen)


def stroke(painter, color, width):
    # a wide line of the cycle color, e.g. the band a tool cuts
    painter.setBrush(Qt.NoBrush)
    painter.setPen(pen(QColor(*color, FILL_ALPHA), width))


def polygon(points):
    return QPolygonF([QPointF(x, y) for x, y in points])


def turn_arrow(painter, color, clockwise = True):
    # a circular arrow, for the rotary axes
    r = 5.5
    path = QPainterPath()
    start, span = (120, -300) if clockwise else (60, 300) # degrees, counterclockwise positive, Y up like Qt arcs
    path.arcMoveTo(CENTER - r, CENTER - r, 2 * r, 2 * r, start)
    path.arcTo(CENTER - r, CENTER - r, 2 * r, 2 * r, start, span)
    painter.setBrush(Qt.NoBrush)
    painter.setPen(pen(color, 1.8))
    painter.drawPath(path)
    # arrowhead at the end of the arc, pointing along it
    end = path.currentPosition()
    tangent = path.angleAtPercent(1)
    head = QPainterPath()
    head.moveTo(3.2, 0)
    head.lineTo(-1.6, 2.6)
    head.lineTo(-1.6, -2.6)
    head.closeSubpath()
    painter.save()
    painter.translate(end)
    painter.rotate(-tangent)
    painter.setPen(Qt.NoPen)
    painter.setBrush(color)
    painter.drawPath(head)
    painter.restore()
