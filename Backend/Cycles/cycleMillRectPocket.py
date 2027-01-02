import numpy as np
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPen, QColor, QBrush, QPolygonF, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import RoundedRect
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError
from Backend.i18n import tr


class CycleMillRectPocket(Cycle):
    name = tr("Rect Pocket")
    moves = staticmethod(cycleMoves.mill_rect_pocket)
    code = "Mill_Rect_Pocket"
    color = (255, 140, 38) # orange
    _default_params = {
        "X_START": [tr("X Start Position"), 0],
        "Y_START": [tr("Y Start Position"), 0],
        "X_END": [tr("X End Position"), 30],
        "Y_END": [tr("Y End Position"), 0],
        "WIDTH": [tr("Width"), 20],
        "CORNER_RADIUS": [tr("Corner Radius"), 4],
        "Z": [tr("Z Position"), 5],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "HELIX_RATIO": [tr("Helix Ratio"), 0.6],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    description = (tr('Mills a closed rectangular pocket with rounded corners. The line Start → End is one side wall, the pocket '
                   '**extends Width to its left** (seen in the direction Start → End). Each pass plunges in a helix at the center, '
                   'spirals out to the full width, clears the long side with half circles, then the corners and the contour.'))
    _hints = {
        'X_START': tr('First corner of the pocket, on the side wall Start → End.'),
        'Y_START': tr('First corner of the pocket, on the side wall Start → End.'),
        'X_END': tr('Second corner of the pocket, on the side wall Start → End.'),
        'Y_END': tr('Second corner of the pocket, on the side wall Start → End.'),
        'WIDTH': tr('Width: size of the pocket perpendicular to Start → End, it lies **to the left of the direction Start → End**.'),
        'CORNER_RADIUS': tr('Corner Radius: radius of all four corners. **Must be at least 1 mm larger than the tool radius, '
                         'and Start → End and Width must be at least 2 × Corner Radius.**'),
        'HELIX_RATIO': tr('Helix Ratio: radius of the helix entry at the center as a fraction of the tool radius '
                       '(helix radius = tool radius × ratio). **The shorter side must be at least 2 × (helix radius + tool radius) + 0.2.** **Above 0 and at most 1**, a larger helix leaves a post in the middle.'),
    }

    def sketch_xy(self):
        cut = sketch.rounded_rect(10, 10, 70, 40, 6)
        return [sketch.Area([(0, 0), (80, 0), (80, 50), (0, 50)], "stock"),
                sketch.Area(cut, "cut"),
                sketch.Line(cut + cut[:1], "wall"),
                sketch.Line(sketch.circle(40, 25, 4), "path", ("HELIX_RATIO",)),
                *sketch.start_end((10, 10), (70, 10)),
                sketch.radius(16, 34, 6, 135, ("CORNER_RADIUS",)),
                sketch.Dim((70, 10), (70, 40), ("WIDTH",), -5)]

    def errors(self, tool):
        errors = []
        r_corner = self.value("CORNER_RADIUS")
        if tool is not None:
            r_tool = tool.values["diameter"] / 2
            if r_corner - r_tool < 1:
                errors.append(CycleError(tr("Corner Radius ({radius}) must be at least 1 larger than the tool radius "
                                            "({tool}).").format(radius=f"{r_corner:g}", tool=f"{r_tool:g}"),
                                         "CORNER_RADIUS"))
            elif r_corner - r_tool - self.finish_allowance(tool) <= 0:
                errors.append(CycleError(tr("Corner Radius ({radius}) must be larger than the tool radius + Finishing "
                                            "Allowance ({sum}).").format(radius=f"{r_corner:g}",
                                                                         sum=f"{r_tool + self.finish_allowance(tool):g}"),
                                         "FINISH_ALLOWANCE"))
        errors += self.stock_z_errors(tool)
        errors += self.finish_errors(tool)
        length = np.hypot(self.value("X_END") - self.value("X_START"), self.value("Y_END") - self.value("Y_START"))
        width = self.value("WIDTH")
        if length < 2 * r_corner or width < 2 * r_corner:
            # only the width too small is a clear reason, Start → End is two points
            key = "WIDTH" if length >= 2 * r_corner else None
            errors.append(CycleError(tr("Start → End ({length}) and Width ({width}) must be at least 2 × Corner Radius "
                                        "({minimum}).").format(length=f"{length:g}", width=f"{width:g}",
                                                               minimum=f"{2 * r_corner:g}"), key))
        helix_errors = self.helix_errors(tool)
        errors += helix_errors
        if tool is not None and not helix_errors:
            # the helix at the center has to fit into the shorter side
            r_tool = tool.values["diameter"] / 2
            r_helix = round(r_tool * self.value("HELIX_RATIO"), 2)
            # the roughing of the pocket, smaller by the finishing allowance, around it
            allowance = self.finish_allowance(tool)
            if min(length, width) / 2 - r_tool - allowance - r_helix < 0.1:
                errors.append(CycleError(tr("The helix (radius {radius}) doesn't fit, the shorter side must be at least "
                                            "{minimum} long (with the Finishing Allowance).").format(
                    radius=f"{r_helix:g}", minimum=f"{2 * (r_helix + r_tool + allowance) + 0.2:g}")))
        return errors

    def contour(self):
        # outline in scene coordinates (Y flipped), corners rounded with CORNER_RADIUS
        p1 = np.array([self.params["X_START"][1], self.params["Y_START"][1]], dtype=float)
        p2 = np.array([self.params["X_END"][1], self.params["Y_END"][1]], dtype=float)
        length = np.linalg.norm(p2 - p1)
        u = (p2 - p1) / length if length > 0 else np.array([1.0, 0.0])
        n = np.array([-u[1], u[0]]) # left normal in machine coordinates, into the pocket like v10e in cycleMoves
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

    def cut_shape(self, tool_radius):
        radius = self.value("CORNER_RADIUS")
        return RoundedRect(self.value("X_START"), self.value("Y_START"), self.value("X_END"), self.value("Y_END"),
                           self.value("WIDTH"), radius, radius)

    def paint_icon(self, painter):
        cycleIcon.area(painter, self.color)
        painter.drawRoundedRect(QRectF(1.5, 3.5, 13, 9), 2.5, 2.5)

    def size_handles(self):
        # the opposite wall, across from the middle of Start → End
        return [self.left_size_handle("WIDTH")]

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        x2 = self.params["X_END"][1]
        y2 = -self.params["Y_END"][1]
        transparency = self.helper.set_transparency(highlight)

        item = scene.addPolygon(QPolygonF(self.contour()))
        item.setBrush(QBrush(QColor(*self.color, transparency)))
        outline = QPen(Qt.black)
        outline.setCosmetic(True)
        item.setPen(outline)

        # side wall Start → End with an arrow, the pocket lies on its left
        pen = QPen(QColor(255, 0, 0))  # red line
        pen.setCosmetic(True)
        pen.setWidth(2)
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
        rect.setBrush(QBrush(QColor(*self.color, transparency)))

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)

        scene.addItem(rect)
