from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap

from Backend.cycleIcon import ICON_BOX

ICON_SIZE = 18 # pixels in the cycle list


def cycle_icon(cycle, size = ICON_SIZE, pixel_ratio = 1.0):
    # the symbol of Cycle.paint_icon() in the color of the cycle in the 2D views, sharp on high resolution screens
    pixmap = QPixmap(round(size * pixel_ratio), round(size * pixel_ratio))
    pixmap.setDevicePixelRatio(pixel_ratio)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / ICON_BOX, size / ICON_BOX)
    cycle.paint_icon(painter)
    painter.end()
    return QIcon(pixmap)
