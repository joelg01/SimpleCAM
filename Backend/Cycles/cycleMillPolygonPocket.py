import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPen, QColor, QBrush, QPolygonF, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import RegularPolygon
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError, SizeHandle
from Backend.i18n import tr


class CycleMillPolygonPocket(Cycle):
    name = tr("Polygon Pocket")
    moves = staticmethod(cycleMoves.mill_polygon_pocket)
    code = "Mill_Polygon_Pocket"
    color = (255, 90, 160) # pink
    _default_params = {
        "X_START": [tr("X Middle Position"), 0],
        "Y_START": [tr("Y Middle Position"), 0],
        "CORNERS": [tr("Corners"), 6],
        "ROTATION": [tr("Rotation"), 0],
        "WIDTH": [tr("Incircle Diameter"), 10],
        "CORNER_RADIUS": [tr("Corner Radius"), 0],
        "Z": [tr("Z Position"), 5],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "HELIX_RATIO": [tr("Helix Ratio"), 0.6],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    _points = [("X_START", "Y_START")]
    description = tr('Mills a regular polygon pocket with the first corner at the Rotation angle from X+. First clears the incircle like a circular pocket, then mills out the corners with smaller and smaller arcs.')
    _hints = {
        'X_START': tr('Center of the polygon.'),
        'Y_START': tr('Center of the polygon.'),
        'CORNERS': tr('Corners: number of corners, **at least 3**. With Rotation 0 the first corner is in X+: 6 has its flats parallel to X, 4 is a diamond.'),
        'ROTATION': tr('Rotation: angle of the first corner in degrees from X+, **counterclockwise**. E.g. 45 turns a square with 4 corners so that its sides are parallel to X and Y.'),
        'WIDTH': tr('Incircle Diameter: diameter of the circle touching all flats. For an even number of corners this is the **width across flats**, e.g. 13 for an M8 nut.'),
        'CORNER_RADIUS': tr('Corner Radius: radius of the finished corners. **0 leaves the radius of the tool**, else it must be at least the tool radius and at most half the Incircle Diameter. **A radius clearly larger than the tool is easier on it**, in a corner as small as the tool more of the cutter is engaged.'),
        'HELIX_RATIO': tr('Helix Ratio: radius of the helix entry of the circular pocket that clears the center, as a fraction of the tool radius (helix radius = tool radius × ratio). **The Incircle Diameter must be at least 2 × (helix radius + tool radius) + 0.2.** **Above 0 and at most 1**, a larger helix leaves a post in the middle.'),
    }

    def sketch_xy(self):
        # the current number of corners, the rotation larger than 0 so that its angle can be seen
        corners = min(max(int(self.value("CORNERS")), 3), 12)
        width, rotation = 36, 25
        r_corner = 5
        reach = (width / 2 - r_corner) / np.cos(np.pi / corners) # to the centers of the corner radii
        middles = sketch.polygon(0, 0, corners, width - 2 * r_corner, rotation)
        directions = [rotation + 360 * i / corners for i in range(corners)]
        cut = [point for (x, y), direction in zip(middles, directions)
               for point in sketch.arc(x, y, r_corner, direction - 180 / corners, direction + 180 / corners, 8)]
        tips = [((reach + r_corner) * np.cos(np.deg2rad(direction)), (reach + r_corner) * np.sin(np.deg2rad(direction)))
                for direction in directions]
        size = reach + r_corner + 5
        flat = np.deg2rad(rotation + 180 / corners)
        across = (width / 2 * np.cos(flat), width / 2 * np.sin(flat))
        return [sketch.Area([(-size, -size), (size, -size), (size, size), (-size, size)], "stock"),
                sketch.Area(cut, "cut"),
                sketch.Line(cut + cut[:1], "wall"),
                *[sketch.Point(corner, ("CORNERS",)) for corner in tips],
                sketch.Line([(0, 0), (size, 0)], "axis"),
                sketch.Line([(0, 0), tips[0]], "edge", ("ROTATION",)),
                sketch.angle(0, 0, 12, 0, rotation, ("ROTATION",)),
                sketch.radius(*middles[1], r_corner, directions[1], ("CORNER_RADIUS",)),
                sketch.Line(sketch.circle(0, 0, 4), "path", ("HELIX_RATIO",)),
                sketch.Point((0, 0), ("X_START", "Y_START")),
                sketch.Dim((-across[0], -across[1]), across, ("WIDTH",))]

    def corners(self):
        return max(int(self.value("CORNERS")), 3)

    def corner_radius(self, tool_radius):
        # of the finished corners: CORNER_RADIUS, but at least what the tool leaves and at most the incircle
        return max(min(self.value("CORNER_RADIUS"), self.value("WIDTH") / 2), tool_radius)

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        errors += self.finish_errors(tool)
        if int(self.value("CORNERS")) < 3:
            errors.append(CycleError(tr("Corners ({count}) must be at least 3.").format(count=int(self.value('CORNERS'))),
                                     "CORNERS"))
        r_corner = self.value("CORNER_RADIUS")
        if r_corner < 0:
            errors.append(CycleError(tr("Corner Radius ({radius}) must not be negative.").format(radius=f"{r_corner:g}"),
                                     "CORNER_RADIUS"))
        elif r_corner > self.value("WIDTH") / 2:
            errors.append(CycleError(tr("Corner Radius ({radius}) must be at most Incircle Diameter / 2 ({maximum}).").format(
                radius=f"{r_corner:g}", maximum=f"{self.value('WIDTH') / 2:g}"), "CORNER_RADIUS"))
        elif tool is not None and 0 < r_corner < tool.values["diameter"] / 2:
            errors.append(CycleError(tr("Corner Radius ({radius}) must be 0 (the radius of the tool) or at least the "
                                        "tool radius ({tool}).").format(
                radius=f"{r_corner:g}", tool=f"{tool.values['diameter'] / 2:g}"), "CORNER_RADIUS"))
        helix_errors = self.helix_errors(tool)
        errors += helix_errors
        if tool is not None and not helix_errors:
            # the center is cleared like a circular pocket, its helix has to fit into the incircle
            r_tool = tool.values["diameter"] / 2
            r_helix = cycleMoves.helix_radius(r_tool, self.value("HELIX_RATIO"))
            inside = r_helix + r_tool + self.finish_allowance(tool)
            if self.value("WIDTH") / 2 - inside < 0.1 - 1e-9:
                errors.append(CycleError(tr("Incircle Diameter / 2 ({radius}) must be at least 0.1 larger than helix radius + "
                                            "tool radius + Finishing Allowance ({inside}), the Incircle Diameter at least "
                                            "{minimum}. A smaller Helix Ratio needs less room.").format(
                    radius=f"{self.value('WIDTH') / 2:g}", inside=f"{inside:g}", minimum=f"{2 * inside + 0.2:g}"), "WIDTH"))
        return errors

    def turn(self, angle_deg):
        self.params["ROTATION"][1] += angle_deg

    def cut_shape(self, tool_radius):
        return RegularPolygon(self.value("X_START"), self.value("Y_START"), self.corners(), self.value("WIDTH"),
                              self.corner_radius(tool_radius), self.value("ROTATION"))

    def outline(self, tool_radius):
        # outline in machine coordinates: the flats are on the incircle, the corners rounded with corner_radius()
        corners = self.corners()
        tool_radius = self.corner_radius(tool_radius)
        s = max(0, self.params["WIDTH"][1] / 2 - tool_radius) / np.cos(np.pi / corners) # center to corner of the tool path
        points = []
        for corner in range(corners):
            angle = np.deg2rad(self.params["ROTATION"][1]) + 2 * np.pi * corner / corners
            for a in np.linspace(angle - np.pi / corners, angle + np.pi / corners, 9):
                points.append((self.params["X_START"][1] + s * np.cos(angle) + tool_radius * np.cos(a),
                               self.params["Y_START"][1] + s * np.sin(angle) + tool_radius * np.sin(a)))
        return points

    def paint_icon(self, painter):
        cycleIcon.area(painter, self.color)
        painter.drawPolygon(cycleIcon.polygon(sketch.polygon(cycleIcon.CENTER, cycleIcon.CENTER, 6, 12, 0)))

    def size_handles(self):
        # the middle of the flat between the first two corners, on the incircle
        angle = np.deg2rad(self.value("ROTATION")) + np.pi / self.corners()
        return [SizeHandle("WIDTH", (self.value("X_START"), self.value("Y_START")),
                           (float(np.cos(angle)), float(np.sin(angle))), 2)]

    def paint_xy(self, scene, tool_radius, highlight = False):
        transparency = self.helper.set_transparency(highlight)
        item = scene.addPolygon(QPolygonF([QPointF(x, -y) for x, y in self.outline(tool_radius)]))
        item.setBrush(QBrush(QColor(*self.color, transparency)))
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
        rect.setBrush(QBrush(QColor(*self.color, transparency)))

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)

        scene.addItem(rect)
