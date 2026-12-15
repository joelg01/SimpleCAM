import numpy as np
from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGraphicsItem

from Backend.simulation import CUT, PLUNGE, TRAVEL
from Frontend.colors import Colors

DRAW_ORDER = (TRAVEL, PLUNGE, CUT) # the last one on top
LINE_WIDTH = {TRAVEL: 1.0, PLUNGE: 1.5, CUT: 1.5} # px
ANTIALIAS_LIMIT = 5000 # lines, more are drawn without smoothing so that moving the view doesn't stutter


def path_colors():
    # RGB 0..1 per kind of move (its index)
    colors = np.zeros((3, 3))
    for kind, color in ((TRAVEL, Colors.path_travel), (CUT, Colors.path_cut), (PLUNGE, Colors.path_plunge)):
        colors[kind] = QColor(color).getRgbF()[:3]
    return colors


class ToolpathItem(QGraphicsItem):
    """
    The moves of a Timeline that have run in a 2D view, not the ones ahead. Only the lines in the repainted area are
    drawn: while the simulation plays that is the small area around the tool.
    """
    def __init__(self, timeline, view):
        super().__init__()
        self.setFlag(QGraphicsItem.ItemUsesExtendedStyleOption) # paint() gets the exact area to repaint
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setZValue(800) # above the cycles, below their outline, the handles and the tool
        self.columns = [0, 1 if view == "xy" else 2]
        # x0, y0, x1, y1 in the scene, which is flipped
        lines = np.hstack((timeline.starts[:, self.columns], timeline.ends[:, self.columns])) * (1, -1, 1, -1)
        self.low = np.minimum(lines[:, :2], lines[:, 2:])
        self.high = np.maximum(lines[:, :2], lines[:, 2:])
        self.lines = [QLineF(*line) for line in lines.tolist()]
        self.kinds = timeline.kinds
        self.segment = 0 # the running one, all before it are done
        self.tip = None # where the tool is on it
        (x0, y0), (x1, y1) = self.low.min(axis=0), self.high.max(axis=0)
        self.rect = QRectF(x0, y0, x1 - x0, y1 - y0).adjusted(-1, -1, 1, 1)
        self.pens = []
        for kind, color in enumerate(path_colors()):
            pen = QPen(QColor.fromRgbF(*color.tolist()), LINE_WIDTH[kind])
            pen.setCosmetic(True) # the same width at every zoom
            self.pens.append(pen)

    def boundingRect(self):
        return self.rect

    def set_state(self, state):
        # repaints only the area of the lines that change
        tip = state.part[self.columns] * (1, -1)
        points = [tip] if self.tip is None else [tip, self.tip]
        first, last = sorted((self.segment, state.segment))
        changed = slice(min(first, len(self.lines) - 1), last + 1)
        low = np.min([*points, self.low[changed].min(axis=0)], axis=0)
        high = np.max([*points, self.high[changed].max(axis=0)], axis=0)
        self.segment = state.segment
        self.tip = tip
        self.update(QRectF(QPointF(*low.tolist()), QPointF(*high.tolist())).adjusted(-1, -1, 1, 1))

    def paint(self, painter, option, widget = None):
        area = option.exposedRect
        low, high = self.low[:self.segment], self.high[:self.segment]
        shown = ((high[:, 0] >= area.left() - 1) & (low[:, 0] <= area.right() + 1)
                 & (high[:, 1] >= area.top() - 1) & (low[:, 1] <= area.bottom() + 1))
        index = np.flatnonzero(shown)
        painter.setRenderHint(QPainter.Antialiasing, len(index) <= ANTIALIAS_LIMIT)
        for kind in DRAW_ORDER:
            lines = [self.lines[i] for i in index[self.kinds[index] == kind].tolist()]
            if lines:
                painter.setPen(self.pens[kind])
                painter.drawLines(lines)
        if self.tip is not None and self.segment < len(self.lines):
            # the part of the running line behind the tool
            painter.setPen(self.pens[int(self.kinds[self.segment])])
            painter.drawLine(QLineF(self.lines[self.segment].p1(), QPointF(*self.tip.tolist())))
