from PySide6.QtGui import QPen, QColor, QBrush, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cycle import Cycle


class CycleMillOpenRectPocket(Cycle):
    name = "Open Rect Pocket"
    code = "Mill_Open_Rect_Pocket"
    _default_params = {
        "X_START": ["X Start Position", 0],
        "Y_START": ["Y Start Position", 0],
        "X_END": ["X End Position", 0],
        "Y_END": ["Y End Position", 0],
        "Z": ["Z Position", 5],
        "CORNER_RADIUS": ["Corner Radius", 5],
        "STOCK_XY": ["Stock in XY", 10],
        "STOCK_Z": ["Stock in Z", 10]
    }
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    description = 'Mills a pocket that is open on one side. The line Start → End is the closed side wall, the pocket extends Stock in XY to its left (seen in the direction Start → End) and is limited by the perpendicular lines through Start and End.'
    _hints = {
        'X_START': 'First corner of the pocket, on the closed side wall.',
        'Y_START': 'First corner of the pocket, on the closed side wall.',
        'X_END': 'Second corner of the pocket, on the closed side wall.',
        'Y_END': 'Second corner of the pocket, on the closed side wall.',
        'CORNER_RADIUS': 'Corner Radius: radius of the two inner corners at Start and End. Must be at least 1 mm larger than the tool radius, and Start → End must be at least 2 × Corner Radius long.',
        'STOCK_XY': 'Stock in XY: depth of the pocket away from the wall, measured perpendicular to Start → End.',
    }

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        r = self.params["CORNER_RADIUS"][1]
        stock_xy = self.params["STOCK_XY"][1]
        start, end, dir, perp = self.helper.start_end(self.params)
        transparency = self.helper.set_transparency(highlight)
        brush = QBrush(QColor(255, 241, 38, transparency)) #yellow
        scene.paint_rectangle(x, y, x2, y2, -stock_xy, brush, r)
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setCosmetic(True)
        pen.setWidth(3)
        scene.addLine(x, y, x2, y2, pen) # main line
        dx = perp[0] * stock_xy
        dy = perp[1] * stock_xy
        scene.addLine(x, y, x + dx, y + dy, pen) # line in with arrow
        scene.addLine(x, y, x + 2 * perp[0] - dir[0], y + 2 * perp[1] - dir[1], pen)
        scene.addLine(x, y, x + 2 * perp[0] + dir[0], y + 2 * perp[1] + dir[1], pen)
        scene.addLine(x2, y2, x2 + dx, y2 + dy, pen) # line out

    def paint_xz(self, scene, tool_radius, highlight = False):
        stock_z = -self.params["STOCK_Z"][1]
        z = -self.params["Z"][1]
        stock_xy = self.params["STOCK_XY"][1]

        start, end, dir, perp = self.helper.start_end(self.params)

        x_min = min(start[0], end[0], start[0] + perp[0]* stock_xy, end[0] + perp[0] * stock_xy)
        x_max = max(start[0], end[0], start[0] + perp[0] * stock_xy, end[0] + perp[0] * stock_xy)

        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, x_max - x_min, stock_z)
        rect.setPos(x_min, z)

        brush = QBrush(QColor(255, 241, 38, transparency)) #yellow
        rect.setBrush(brush)

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        rect.setPen(pen)

        scene.addItem(rect)
