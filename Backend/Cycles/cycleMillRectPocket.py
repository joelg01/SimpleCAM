import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPen, QColor, QBrush, QPolygonF, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cycle import Cycle


class CycleMillRectPocket(Cycle):
    name = "Rect Pocket"
    code = "Mill_Rect_Pocket"
    _default_params = {
        "X_START": ["X Start Position", 0],
        "Y_START": ["Y Start Position", 0],
        "X_END": ["X End Position", 30],
        "Y_END": ["Y End Position", 0],
        "WIDTH": ["Width", 20],
        "CORNER_RADIUS": ["Corner Radius", 4],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5],
        "HELIX_RATIO": ["Helix Ratio", 0.6]
    }
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    description = ('Mills a closed rectangular pocket with rounded corners. The line Start → End is one side wall, the pocket '
                   'extends Width to its left (seen in the direction Start → End). Each pass plunges in a helix at the center, '
                   'spirals out to the full width, clears the long side with half circles, then the corners and the contour.')
    _hints = {
        'X_START': 'First corner of the pocket, on the side wall Start → End.',
        'Y_START': 'First corner of the pocket, on the side wall Start → End.',
        'X_END': 'Second corner of the pocket, on the side wall Start → End.',
        'Y_END': 'Second corner of the pocket, on the side wall Start → End.',
        'WIDTH': 'Width: size of the pocket perpendicular to Start → End, it lies to the left of the direction Start → End.',
        'CORNER_RADIUS': 'Corner Radius: radius of all four corners. Must be at least 1 mm larger than the tool radius, '
                         'and Start → End and Width must be at least 2 × Corner Radius.',
        'HELIX_RATIO': 'Helix Ratio: radius of the helix entry at the center as a fraction of the tool radius '
                       '(helix radius = tool radius × ratio). The shorter side must be at least 2 × (helix radius + tool radius) + 0.2.',
    }

    def contour(self):
        # outline in scene coordinates (Y flipped), corners rounded with CORNER_RADIUS
        p1 = np.array([self.params["X_START"][1], self.params["Y_START"][1]], dtype=float)
        p2 = np.array([self.params["X_END"][1], self.params["Y_END"][1]], dtype=float)
        length = np.linalg.norm(p2 - p1)
        u = (p2 - p1) / length if length > 0 else np.array([1.0, 0.0])
        n = np.array([-u[1], u[0]]) # left normal in machine coordinates, into the pocket like v10e in the macro
        width = self.params["WIDTH"][1]
        r = min(self.params["CORNER_RADIUS"][1], length / 2, width / 2)
        r = max(r, 0)
        points = []
        # corner centers in local coordinates (along u, along n), counterclockwise, with the angle where each arc starts
        for a, b, start in ((length - r, r, -90), (length - r, width - r, 0), (r, width - r, 90), (r, r, 180)):
            for angle in np.deg2rad(np.linspace(start, start + 90, 9)):
                p = p1 + (a + r * np.cos(angle)) * u + (b + r * np.sin(angle)) * n
                points.append(QPointF(p[0], -p[1]))
        return points

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        transparency = self.helper.set_transparency(highlight)

        item = scene.addPolygon(QPolygonF(self.contour()))
        item.setBrush(QBrush(QColor(255, 140, 38, transparency))) # orange
        outline = QPen(Qt.black)
        outline.setCosmetic(True)
        item.setPen(outline)

        # side wall Start → End with an arrow, the pocket lies on its left
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setCosmetic(True)
        pen.setWidth(3)
        start, end, dir, perp = self.helper.start_end(self.params)
        scene.addLine(x, y, x2, y2, pen)
        scene.addLine(x2, y2, x2 + perp[0] - 2 * dir[0], y2 + perp[1] - 2 * dir[1], pen)
        scene.addLine(x2, y2, x2 - perp[0] - 2 * dir[0], y2 - perp[1] - 2 * dir[1], pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        xs = [point.x() for point in self.contour()]
        x_min = min(xs)
        x_max = max(xs)

        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, x_max - x_min, stock_z)
        rect.setPos(x_min, z)
        rect.setBrush(QBrush(QColor(255, 140, 38, transparency))) # orange

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        pen.setWidth(2)
        rect.setPen(pen)

        scene.addItem(rect)
