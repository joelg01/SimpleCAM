from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QPolygonF, QFont
from PySide6.QtWidgets import QWidget, QSizePolicy

from Frontend.colors import Colors
from Frontend.CustomElements.sketchView import HIGHLIGHT

HIGHLIGHT_STRONG = QColor(HIGHLIGHT)
HIGHLIGHT_STRONG.setAlpha(170) # over the yellow cutter

ARROW = 6 # px, arrowheads of the speed and feed arrows


class ToolView(QWidget):
    """
    Side view of a tool, clamped in a simplified HSK holder with an ER16 collet nut.
    The cutting part of the tool is yellow, the shank gray. Units are mm, y points down
    and 0 is the face of the HSK flange (contact face of the spindle nose).
    """
    holder_length = 50 # from the flange face to the bottom of the collet nut

    # holder outline as (y, half width), the cylindrical body between flange and nut stretches to the holder length
    _taper = [(-26, 17), (0, 19)]
    _flange = [(0, 31.5), (5, 31.5), (5, 27.5), (9, 27.5), (9, 31.5), (16, 31.5), (16, 14)]
    nut_height = 18 # ER16 collet nut, Ø32
    collet_half_width = 8.5 # front of the ER16 collet, visible inside the nut
    collet_depth = 20 # how far the shank reaches into the collet

    color_holder = QColor("#b4b9bf")
    color_nut = QColor("#3c3f44")
    color_shank = QColor("#8c8f94")
    color_cutter = QColor("#f2c418")

    def __init__(self):
        super().__init__()
        self.tool = None
        self.key = None # the value of the tool page that is selected, drawn orange
        self.setMinimumWidth(200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding) # the title above keeps its height

    def set_tool(self, tool):
        self.tool = tool
        self.update()

    def set_key(self, key):
        if key != self.key:
            self.key = key
            self.update()

    def pen(self, key, width = 0):
        # cosmetic pen, orange for the selected value
        pen = QPen(HIGHLIGHT if key == self.key else QColor("#202020"), 2 if key == self.key else width)
        pen.setCosmetic(True)
        return pen

    def holder_outline(self):
        # (outline of the body, outline of the nut), one side each
        nut_top = self.holder_length - self.nut_height
        body = [(16, 14), (nut_top, 14)] # cylinder, Ø28 a bit smaller than the nut
        nut = [(nut_top, 16), (self.holder_length - 3, 16), (self.holder_length, 12)]
        return self._taper + self._flange + body, nut

    def geometry(self):
        # (diameter, cutter length, y of the tip), the length is measured from the flange face to the tip
        d = max(self.tool.values["diameter"], 0.1)
        cutter = max(self.tool.values["cutter_length"], 0)
        return d, cutter, self.tool.values["length"]

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(Colors.background_panel)) # same as the lists next to it
        if self.tool is None:
            return
        d, cutter, tip = self.geometry()

        # fit the drawing into the widget, the dimension texts get a margin in pixels
        top = self._taper[0][0]
        bottom = max(tip, self.holder_length)
        left = -max(41.5, d / 2 + 2) # out to the dimension lines
        right = max(31.5, d / 2 + 24)
        height = bottom - top
        margin_side, margin_top, margin_bottom = 40, 10, 25
        scale = min((self.width() - 2 * margin_side) / (right - left),
                    (self.height() - margin_top - margin_bottom) / height)
        scale = max(scale, 0.01)
        painter.translate((self.width() - (left + right) * scale) / 2,
                          margin_top + (self.height() - margin_top - margin_bottom - height * scale) / 2)
        painter.scale(scale, scale)
        painter.translate(0, -top)
        outline = QPen(QColor("#202020"), 0) # cosmetic pen: 1 px at every scale

        # tool first, the holder covers the clamped part of the shank
        r = d / 2
        painter.setPen(outline)
        painter.setBrush(self.color_shank)
        shank_top = self.holder_length - self.collet_depth
        if tip - cutter > shank_top:
            painter.drawRect(QRectF(-r, shank_top, d, tip - cutter - shank_top))
        cutter_rect = QRectF(-r, tip - cutter, d, cutter)
        painter.setBrush(self.color_cutter)
        painter.drawRect(cutter_rect)
        # flutes as diagonal lines
        painter.save()
        painter.setClipRect(cutter_rect)
        painter.setPen(self.pen("tooth_count") if self.key == "tooth_count" else QPen(QColor("#a07d00"), 0))
        pitch = max(d, 1.0)
        y = tip - cutter - d
        while y < tip:
            painter.drawLine(QPointF(-r, y + d), QPointF(r, y))
            y += pitch
        painter.restore()

        painter.setPen(outline)
        painter.setBrush(self.color_holder)
        holder, nut = self.holder_outline()
        painter.drawPolygon(self.mirrored(holder))
        painter.setBrush(self.color_nut)
        painter.drawPolygon(self.mirrored(nut))
        # front of the collet with the tool inside
        painter.setBrush(self.color_holder)
        painter.drawRect(QRectF(-self.collet_half_width, self.holder_length - 1.5, 2 * self.collet_half_width, 1.5))
        painter.setBrush(self.color_shank)
        painter.drawRect(QRectF(-r, self.holder_length - 1.5, d, 1.5))

        # the selected value on the cutter: its outline, the depth of a pass or the engaged cross-section
        values = self.tool.values
        step = min(max(values["step_z"], 0), tip) # a pass, at most up to the flange
        engaged = None # (width, depth) of the cutting cross-section
        visible = (max(tip - cutter, self.holder_length) + tip) / 2 # middle of the cutter below the collet nut
        painter.save()
        painter.setClipRect(QRectF(left, self.holder_length, right - left, bottom + 10)) # not into the nut
        painter.setBrush(Qt.NoBrush)
        if self.key == "diameter":
            painter.setPen(self.pen("diameter"))
            painter.drawLine(QPointF(-r, tip - cutter), QPointF(-r, tip))
            painter.drawLine(QPointF(r, tip - cutter), QPointF(r, tip))
        elif self.key == "cutter_length":
            painter.setPen(self.pen("cutter_length"))
            painter.drawRect(cutter_rect)
        elif self.key == "step_z" and step > 0:
            painter.setPen(self.pen("step_z"))
            painter.setBrush(HIGHLIGHT_STRONG)
            painter.drawRect(QRectF(-r, tip - step, d, step))
        elif self.key == "cutting_area":
            depth = min(step, cutter) if min(step, cutter) > 0 else min(1.0, d)
            width = min(max(values["cutting_area"], 0) / depth, d)
            engaged = (width, depth)
            painter.setPen(self.pen("cutting_area"))
            painter.setBrush(HIGHLIGHT_STRONG)
            painter.drawRect(QRectF(r - width, tip - depth, width, depth)) # beside the material on the right
        painter.restore()

        # dimensions: length on the left, cutter length on the right, diameter below the tip, a pass left of the tool
        x = -31.5 - 8
        painter.setPen(self.pen("length"))
        painter.drawLine(QPointF(-32.5, 0), QPointF(x - 2, 0))
        painter.drawLine(QPointF(-r - 1, tip), QPointF(x - 2, tip))
        painter.drawLine(QPointF(x, 0), QPointF(x, tip))
        x = max(r, 16) + 6
        painter.setPen(self.pen("cutter_length"))
        painter.drawLine(QPointF(r + 1, tip - cutter), QPointF(x + 2, tip - cutter))
        painter.drawLine(QPointF(r + 1, tip), QPointF(x + 2, tip))
        painter.drawLine(QPointF(x, tip - cutter), QPointF(x, tip))
        x_step = -r - 4
        if self.key == "step_z":
            painter.setPen(self.pen("step_z"))
            painter.drawLine(QPointF(-r, tip - step), QPointF(x_step - 1, tip - step))
            painter.drawLine(QPointF(x_step, tip - step), QPointF(x_step, tip))

        # texts and arrows in pixels, a font scaled down to mm renders badly
        to_screen = painter.transform()
        painter.resetTransform()
        font = QFont()
        font.setPixelSize(12)
        painter.setFont(font)
        def text(key, rect, align, string):
            painter.setPen(HIGHLIGHT if key == self.key else QColor("#202020"))
            painter.drawText(rect, align, string)
        p = to_screen.map(QPointF(-31.5 - 8, tip / 2))
        text("length", QRectF(p.x() - 64, p.y() - 10, 60, 20), Qt.AlignRight | Qt.AlignVCenter, f"{tip:g}")
        p = to_screen.map(QPointF(x, tip - cutter / 2))
        text("cutter_length", QRectF(p.x() + 4, p.y() - 10, 60, 20), Qt.AlignLeft | Qt.AlignVCenter, f"{cutter:g}")
        p = to_screen.map(QPointF(0, tip))
        text("diameter", QRectF(p.x() - 40, p.y() + 3, 80, 16), Qt.AlignHCenter | Qt.AlignTop, f"Ø{d:g}")
        left = to_screen.map(QPointF(-r, 0)).x() # the left side of the tool on the screen
        if self.key == "step_z":
            p = to_screen.map(QPointF(x_step, tip - step / 2))
            text("step_z", QRectF(p.x() - 84, p.y() - 10, 80, 20), Qt.AlignRight | Qt.AlignVCenter, f"{step:g}")
        elif engaged is not None:
            p = to_screen.map(QPointF(-r, tip - engaged[1] / 2))
            text("cutting_area", QRectF(p.x() - 124, p.y() - 10, 118, 20), Qt.AlignRight | Qt.AlignVCenter,
                 f"{values['cutting_area']:g} mm²")
        elif self.key == "tooth_count":
            p = to_screen.map(QPointF(-r, visible))
            text("tooth_count", QRectF(p.x() - 124, p.y() - 10, 118, 20), Qt.AlignRight | Qt.AlignVCenter,
                 f"{int(values['tooth_count'])} teeth")
        elif self.key == "feed_per_tooth":
            # the tool moves sideways: an arrow pointing away from it
            y = to_screen.map(QPointF(0, visible)).y()
            start, end = QPointF(left - 6, y), QPointF(left - 46, y)
            self.arrow(painter, start, end)
            text("feed_per_tooth", QRectF(end.x() - 124, y - 10, 120, 20), Qt.AlignRight | Qt.AlignVCenter,
                 f"{values['feed_per_tooth']:g} mm per tooth")
        elif self.key == "cutting_speed":
            # the cutting edge turns: an arrow around the front of the cutter
            y = to_screen.map(QPointF(0, visible)).y()
            right = to_screen.map(QPointF(r, 0)).x()
            painter.setPen(self.pen("cutting_speed"))
            painter.setBrush(Qt.NoBrush)
            ellipse = QRectF(left - 8, y - 7, right - left + 16, 14)
            painter.drawArc(ellipse, 180 * 16, 180 * 16) # the half in front, from left to right
            self.arrow(painter, QPointF(right + 4, y + 3), QPointF(right + 8, y), shaft = False)
            text("cutting_speed", QRectF(left - 130, y - 10, 120, 20), Qt.AlignRight | Qt.AlignVCenter,
                 f"{values['cutting_speed']:g} m/min")

    def arrow(self, painter, start, end, shaft = True):
        # in pixels, the head at end
        painter.setPen(QPen(HIGHLIGHT, 2))
        if shaft:
            painter.drawLine(start, end)
        direction = end - start
        length = max((direction.x() ** 2 + direction.y() ** 2) ** 0.5, 1e-9)
        ux, uy = direction.x() / length, direction.y() / length
        painter.setBrush(HIGHLIGHT)
        painter.drawPolygon(QPolygonF([end, QPointF(end.x() - ARROW * ux + ARROW / 2 * uy, end.y() - ARROW * uy - ARROW / 2 * ux),
                                       QPointF(end.x() - ARROW * ux - ARROW / 2 * uy, end.y() - ARROW * uy + ARROW / 2 * ux)]))

    @staticmethod
    def mirrored(points):
        # closed outline from one side of the profile, mirrored on the axis
        right = [QPointF(w, y) for y, w in points]
        left = [QPointF(-w, y) for y, w in reversed(points)]
        return QPolygonF(right + left)
