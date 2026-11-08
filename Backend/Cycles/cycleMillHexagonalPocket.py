import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPen, QColor, QBrush, QPolygonF, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import Hexagon
from Backend.cycle import Cycle, CycleError


class CycleMillHexagonalPocket(Cycle):
    name = "Hexagonal Pocket"
    code = "Mill_Hexagonal_Pocket"
    _default_params = {
        "X_START": ["X Middle Position", 0],
        "Y_START": ["Y Middle Position", 0],
        "WIDTH": ["Hex Size (SW)", 10],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5],
        "HELIX_RATIO": ["Helix Ratio", 0.6]
    }
    # only the center moves with rotate, the macro has a fixed hexagon orientation
    _points = [("X_START", "Y_START")]
    description = 'Mills a hexagonal pocket with the flats parallel to X. First clears the inscribed circle like a circular pocket, then mills out the corners.'
    _hints = {
        'X_START': 'Center of the hexagon.',
        'Y_START': 'Center of the hexagon.',
        'WIDTH': 'Hex Size (SW): width across flats, e.g. 13 for an M8 nut. The distance across corners is SW / 0.866.',
        'HELIX_RATIO': 'Helix Ratio of the circular pocket that clears the center: helix radius = tool radius × ratio.',
    }

    # the macro mills the hexagon with flats at top and bottom (Y) and corners on the X axis

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        if tool is not None:
            r_tool = tool.values["diameter"] / 2
            if self.value("WIDTH") / 2 - r_tool < 0.1:
                errors.append(CycleError(f"Hex Size / 2 ({self.value('WIDTH') / 2:g}) must be at least 0.1 larger than "
                                         f"the tool radius ({r_tool:g}).", "WIDTH"))
        return errors

    def tool_path_corner(self, tool_radius):
        # the tool center follows a hexagon with its flats one tool radius inside, distance center to its corner
        r_path = max(0, self.params["WIDTH"][1] / 2 - tool_radius)
        return r_path / 0.866025

    def cut_shape(self, tool_radius):
        return Hexagon(self.value("X_START"), self.value("Y_START"), self.value("WIDTH"), tool_radius)

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        s = self.tool_path_corner(tool_radius)
        transparency = self.helper.set_transparency(highlight)

        # flats at WIDTH / 2, the corners are rounded with the tool radius around the corners of the tool path
        points = []
        for corner in range(6):
            angle = np.deg2rad(60 * corner)
            cx = x + s * np.cos(angle)
            cy = y + s * np.sin(angle)
            for a in np.linspace(angle - np.pi / 6, angle + np.pi / 6, 9):
                points.append(QPointF(cx + tool_radius * np.cos(a), cy + tool_radius * np.sin(a)))
        hexagon = QPolygonF(points)
        item = scene.addPolygon(hexagon)
        item.setBrush(QBrush(QColor(255, 90, 160, transparency))) # pink
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(2)
        item.setPen(pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        s = self.tool_path_corner(tool_radius) + tool_radius # widest point, at the rounded corners on the X axis
        transparency = self.helper.set_transparency(highlight)

        rect = QGraphicsRectItem(0, 0, 2 * s, stock_z)
        rect.setPos(x - s, z)
        rect.setBrush(QBrush(QColor(255, 90, 160, transparency))) # pink

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)

        scene.addItem(rect)
