import numpy as np
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPen, QColor, QBrush, QPainterPath, QPolygonF, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import Polygons, arc
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError, SizeHandle
from Backend.i18n import tr


class CycleMillArc(Cycle):
    name = tr("Mill Arc")
    moves = staticmethod(cycleMoves.mill_arc)
    code = "Mill_Arc"
    color = (120, 200, 60) # yellow green, a relative of Mill Line
    _default_params = {
        "X_START": [tr("X Start Position"), -5],
        "Y_START": [tr("Y Start Position"), 0],
        "X_END": [tr("X End Position"), 0],
        "Y_END": [tr("Y End Position"), -5],
        "RADIUS": [tr("Radius"), 5],
        "Z": [tr("Z Position"), 5],
        "STOCK_XY": [tr("Stock in XY"), 2.1],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "OVERTRAVEL_START": [tr("Overtravel at Start"), 0],
        "OVERTRAVEL_END": [tr("Overtravel at End"), 0],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    mirror_swapped_params = [("OVERTRAVEL_START", "OVERTRAVEL_END")]
    _points = [("X_START", "Y_START"), ("X_END", "Y_END")]
    description = (tr('Mills along an arc, e.g. a **corner radius on the outside** of a rectangle. The arc Start → End is the '
                   'finished wall, it turns clockwise around the part with its center on the right, the material '
                   '(Stock in XY wide) **lies on its left side** like in Mill Line. The overtravel continues the wall straight along '
                   'the tangent before Start and after End. The tool comes in and leaves along the '
                   'tangents of the arc, **the material beyond the arc ends and the overtravel must be removed already** (the sides of the rectangle).'))
    _hints = {
        'X_START': tr('Start of the arc on the finished wall, for a corner where it touches the first side. **The material to remove lies to the left of the direction Start → End.**'),
        'Y_START': tr('Start of the arc on the finished wall, for a corner where it touches the first side. **The material to remove lies to the left of the direction Start → End.**'),
        'X_END': tr('End of the arc on the finished wall, for a corner where it touches the second side.'),
        'Y_END': tr('End of the arc on the finished wall, for a corner where it touches the second side.'),
        'OVERTRAVEL_START': tr('Overtravel at Start: length of a straight wall along the tangent **before Start**, milled with the arc in every pass. 0: the wall starts at Start.'),
        'OVERTRAVEL_END': tr('Overtravel at End: length of a straight wall along the tangent **after End**, milled with the arc in every pass. 0: the wall ends at End.'),
        'RADIUS': tr('Radius: radius of the finished arc. Its center lies on the right of Start → End, the arc is at most a half circle. **Must be at least half the distance between Start and End.**'),
    }

    def hint(self, key):
        if key != "STOCK_XY":
            return super().hint(key)
        text = tr('Stock in XY: width of the material **left of the arc** that gets removed, measured from the arc '
                  'outwards. It is removed in equal side steps. For a corner the material is thickest in the middle of '
                  'the arc.')
        geometry = self.geometry()
        if geometry is not None:
            corner = self.value("RADIUS") * (1 / np.cos(geometry[3] / 2) - 1)
            text += "\n" + tr("Current values:") + " " + tr("the corner of the tangents lies {distance} from the arc.").format(
                distance=f"{corner:.3g}")
        return text

    def geometry(self):
        # center, angle of Start and of End from the center (radians), clockwise sweep from Start to End.
        # None if the arc doesn't exist (Start = End or radius too small)
        try:
            x1, y1, x2, y2, radius = (self.value(k) for k in ("X_START", "Y_START", "X_END", "Y_END", "RADIUS"))
        except (KeyError, TypeError, ValueError):
            return None
        chord = np.hypot(x2 - x1, y2 - y1)
        if chord < 0.01 or 2 * radius < chord - 0.0001:
            return None
        ux, uy = (x2 - x1) / chord, (y2 - y1) / chord
        h = np.sqrt(max(radius ** 2 - (chord / 2) ** 2, 0))
        center = np.array([(x1 + x2) / 2 + uy * h, (y1 + y2) / 2 - ux * h]) # right normal like cycleMoves.mill_arc
        start = np.arctan2(y1 - center[1], x1 - center[0])
        end = np.arctan2(y2 - center[1], x2 - center[0])
        sweep = (start - end) % (2 * np.pi)
        return center, start, end, sweep

    def sketch_xy(self):
        # the top right corner of a rectangle, rounded, with an overtravel along both sides
        over = ("OVERTRAVEL_START",), ("OVERTRAVEL_END",)
        return [sketch.Area([(0, 0), (60, 0)] + sketch.arc(40, 20, 20, 0, 90) + [(0, 40)], "stock"),
                sketch.Area(sketch.arc(40, 20, 30, 0, 90) + sketch.arc(40, 20, 20, 90, 0), "cut", ("STOCK_XY",)),
                sketch.Area([(26, 40), (40, 40), (40, 50), (26, 50)], "cut", over[0]),
                sketch.Area([(60, 20), (60, 6), (70, 6), (70, 20)], "cut", over[1]),
                sketch.Line([(26, 40)] + sketch.arc(40, 20, 20, 90, 0) + [(60, 6)], "wall", (), True),
                sketch.Point((40, 40), ("X_START", "Y_START")), sketch.Point((60, 20), ("X_END", "Y_END")),
                sketch.radius(40, 20, 20, 20, ("RADIUS",)),
                sketch.Dim((40 + 20 * np.cos(np.pi / 4), 20 + 20 * np.sin(np.pi / 4)),
                           (40 + 30 * np.cos(np.pi / 4), 20 + 30 * np.sin(np.pi / 4)), ("STOCK_XY",), 4),
                sketch.Dim((26, 40), (40, 40), over[0], 16),
                sketch.Dim((60, 20), (60, 6), over[1], 16)]

    def sketch_xz(self):
        return sketch.side_view("step")

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        if self.value("STOCK_XY") < 0.1:
            errors.append(CycleError(tr("Stock in XY ({value}) must be at least 0.1.").format(value=f"{self.value('STOCK_XY'):g}"), "STOCK_XY"))
        errors += self.finish_errors(tool)
        chord = np.hypot(self.value("X_END") - self.value("X_START"), self.value("Y_END") - self.value("Y_START"))
        for key in ("OVERTRAVEL_START", "OVERTRAVEL_END"):
            if self.value(key) < 0:
                errors.append(CycleError(tr("{parameter} ({value}) must not be negative.").format(
                    parameter=self.params[key][0], value=f"{self.value(key):g}"), key))
        if chord < 0.01:
            errors.append(CycleError(tr("Start and End are the same point."), None))
        elif 2 * self.value("RADIUS") < chord - 0.0001:
            errors.append(CycleError(tr("Radius ({radius}) is smaller than half the distance between Start and End "
                                        "({half}).").format(radius=f"{self.value('RADIUS'):g}", half=f"{chord / 2:g}"),
                                     "RADIUS"))
        return errors

    def overtravel(self):
        # the overtravel at Start and at End, not below 0
        return max(self.value("OVERTRAVEL_START"), 0), max(self.value("OVERTRAVEL_END"), 0)

    def outline(self, tool_radius):
        # the band Stock in XY wide outside the arc and its overtravel, the tool radius further along the tangents
        geometry = self.geometry()
        if geometry is None:
            return None
        center, start, end, sweep = geometry
        over_start, over_end = self.overtravel()
        radius = self.value("RADIUS")
        outer = radius + max(self.value("STOCK_XY"), 0)
        us = np.array([np.cos(start), np.sin(start)])
        ue = np.array([np.cos(end), np.sin(end)])
        ts = np.array([us[1], -us[0]]) # clockwise tangents
        te = np.array([ue[1], -ue[0]])
        inner_arc = arc(center, radius, end, end + sweep)[::-1] # clockwise from Start to End
        outer_arc = arc(center, outer, end, end + sweep) # back counterclockwise
        # the corners on the wall are rounded by the tool like in Mill Line (RoundedRect), at most the band width
        rounding = min(tool_radius, outer - radius)
        extend_start, extend_end = over_start + tool_radius, over_end + tool_radius
        angles = np.linspace(0, np.pi / 2, 13)
        start_center = center + us * (radius + rounding) - ts * (extend_start - rounding)
        start_round = [start_center - rounding * (np.cos(a) * ts + np.sin(a) * us) for a in angles]
        end_center = center + ue * (radius + rounding) + te * (extend_end - rounding)
        end_round = [end_center + rounding * (np.sin(a) * te - np.cos(a) * ue) for a in angles]
        return np.vstack((start_round, inner_arc, end_round, [center + ue * outer + te * extend_end],
                          outer_arc, [center + us * outer - ts * extend_start]))

    def cut_shape(self, tool_radius):
        outline = self.outline(tool_radius)
        return None if outline is None else Polygons([outline])

    def paint_icon(self, painter):
        # a quarter ring of removed material around a rounded corner
        inner = QRectF(-4, 6, 14, 14)
        outer = QRectF(-8, 2, 22, 22)
        path = QPainterPath()
        path.arcMoveTo(outer, 0)
        path.arcTo(outer, 0, 90)
        path.arcTo(inner, 90, -90)
        path.closeSubpath()
        cycleIcon.area(painter, self.color, None)
        painter.drawPath(path)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(cycleIcon.pen(cycleIcon.WALL, 1.6))
        painter.drawArc(inner, 0, 90 * 16)

    def size_handles(self):
        # Stock in XY outwards from the middle of the arc, the overtravels along the tangents on the outer edge of the
        # band, so they don't lie on Start and End when they are 0
        geometry = self.geometry()
        if geometry is None:
            return []
        center, start, end, sweep = geometry
        middle = start - sweep / 2
        outer = self.value("RADIUS") + max(self.value("STOCK_XY"), 0)
        us = np.array([np.cos(start), np.sin(start)])
        ue = np.array([np.cos(end), np.sin(end)])
        return [SizeHandle("STOCK_XY", tuple(center), (np.cos(middle), np.sin(middle)), 1, self.value("RADIUS")),
                SizeHandle("OVERTRAVEL_START", tuple(center + us * outer), (-us[1], us[0])),
                SizeHandle("OVERTRAVEL_END", tuple(center + ue * outer), (ue[1], -ue[0]))]

    def paint_xy(self, scene, tool_radius, highlight = False):
        outline = self.outline(tool_radius)
        if outline is None:
            return
        transparency = self.helper.set_transparency(highlight)
        band = scene.addPolygon(QPolygonF([QPointF(x, -y) for x, y in outline]))
        band.setBrush(QBrush(QColor(*self.color, transparency)))
        band_pen = QPen(Qt.black)
        band_pen.setCosmetic(True)
        band.setPen(band_pen)

        # finished wall with the overtravel and an arrow at its end
        center, start, end, sweep = self.geometry()
        radius = self.value("RADIUS")
        over_start, over_end = self.overtravel()
        us = np.array([np.cos(start), np.sin(start)])
        direction = np.array([np.sin(end), -np.cos(end)]) # clockwise tangent at End
        points = np.vstack(([center + us * radius - np.array([us[1], -us[0]]) * over_start],
                            arc(center, radius, end, end + sweep)[::-1]))
        tip = center + radius * np.array([np.cos(end), np.sin(end)]) + direction * over_end
        wall = QPainterPath()
        wall.moveTo(points[0][0], -points[0][1])
        for x, y in list(points[1:]) + [tip]:
            wall.lineTo(x, -y)
        pen = QPen(QColor(255, 0, 0))
        pen.setCosmetic(True)
        pen.setWidth(2)
        scene.addPath(wall, pen)
        side = np.array([-direction[1], direction[0]])
        for sign in (1, -1):
            back = tip - 2 * direction + sign * side
            scene.addLine(tip[0], -tip[1], back[0], -back[1], pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        outline = self.outline(tool_radius)
        if outline is None:
            return
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        x_min, x_max = outline[:, 0].min(), outline[:, 0].max()
        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, x_max - x_min, stock_z)
        rect.setPos(x_min, z)
        rect.setBrush(QBrush(QColor(*self.color, transparency)))
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)
        scene.addItem(rect)
