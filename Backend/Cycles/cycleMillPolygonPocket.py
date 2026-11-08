import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPen, QColor, QBrush, QPolygonF, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import RegularPolygon
from Backend.cycle import Cycle, CycleError


class CycleMillPolygonPocket(Cycle):
    name = "Polygon Pocket"
    code = "Mill_Polygon_Pocket"
    legacy_code = "Mill_Hexagonal_Pocket"
    _default_params = {
        "X_START": ["X Middle Position", 0],
        "Y_START": ["Y Middle Position", 0],
        "CORNERS": ["Corners", 6],
        "ROTATION": ["Rotation", 0],
        "WIDTH": ["Incircle Diameter", 10],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5],
        "HELIX_RATIO": ["Helix Ratio", 0.6]
    }
    _points = [("X_START", "Y_START")]
    description = 'Mills a regular polygon pocket with the first corner at the Rotation angle from X+. First clears the incircle like a circular pocket, then mills out the corners.'
    _hints = {
        'X_START': 'Center of the polygon.',
        'Y_START': 'Center of the polygon.',
        'CORNERS': 'Corners: number of corners, at least 3. With Rotation 0 the first corner is in X+: 6 has its flats parallel to X, 4 is a diamond.',
        'ROTATION': 'Rotation: angle of the first corner in degrees from X+, counterclockwise. E.g. 45 turns a square with 4 corners so that its sides are parallel to X and Y.',
        'WIDTH': 'Incircle Diameter: diameter of the circle touching all flats. For an even number of corners this is the width across flats, e.g. 13 for an M8 nut.',
        'HELIX_RATIO': 'Helix Ratio of the circular pocket that clears the center: helix radius = tool radius × ratio.',
    }

    def corners(self):
        return max(int(self.value("CORNERS")), 3)

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        if int(self.value("CORNERS")) < 3:
            errors.append(CycleError(f"Corners ({int(self.value('CORNERS'))}) must be at least 3.", "CORNERS"))
        if tool is not None:
            r_tool = tool.values["diameter"] / 2
            if self.value("WIDTH") / 2 - r_tool < 0.1:
                errors.append(CycleError(f"Incircle Diameter / 2 ({self.value('WIDTH') / 2:g}) must be at least 0.1 larger than "
                                         f"the tool radius ({r_tool:g}).", "WIDTH"))
        return errors

    def turn(self, angle_deg):
        self.params["ROTATION"][1] += angle_deg

    def cut_shape(self, tool_radius):
        return RegularPolygon(self.value("X_START"), self.value("Y_START"), self.corners(), self.value("WIDTH"), tool_radius,
                              self.value("ROTATION"))

    def outline(self, tool_radius):
        # outline in machine coordinates: the flats are on the incircle, the corners rounded with the tool radius
        corners = self.corners()
        s = max(0, self.params["WIDTH"][1] / 2 - tool_radius) / np.cos(np.pi / corners) # center to corner of the tool path
        points = []
        for corner in range(corners):
            angle = np.deg2rad(self.params["ROTATION"][1]) + 2 * np.pi * corner / corners
            for a in np.linspace(angle - np.pi / corners, angle + np.pi / corners, 9):
                points.append((self.params["X_START"][1] + s * np.cos(angle) + tool_radius * np.cos(a),
                               self.params["Y_START"][1] + s * np.sin(angle) + tool_radius * np.sin(a)))
        return points

    def paint_xy(self, scene, tool_radius, highlight = False):
        transparency = self.helper.set_transparency(highlight)
        item = scene.addPolygon(QPolygonF([QPointF(x, -y) for x, y in self.outline(tool_radius)]))
        item.setBrush(QBrush(QColor(255, 90, 160, transparency))) # pink
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(2)
        item.setPen(pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        xs = [x for x, _ in self.outline(tool_radius)]
        transparency = self.helper.set_transparency(highlight)

        rect = QGraphicsRectItem(0, 0, max(xs) - min(xs), stock_z)
        rect.setPos(min(xs), z)
        rect.setBrush(QBrush(QColor(255, 90, 160, transparency))) # pink

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)

        scene.addItem(rect)
