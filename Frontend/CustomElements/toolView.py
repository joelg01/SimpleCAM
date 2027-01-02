from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QPolygonF, QFont
from PySide6.QtWidgets import QWidget, QSizePolicy

from Backend.i18n import tr
from Frontend.colors import Colors
from Frontend.CustomElements.sketchView import HIGHLIGHT

HIGHLIGHT_STRONG = QColor(HIGHLIGHT)
HIGHLIGHT_STRONG.setAlpha(170) # over the yellow cutter

ARROW = 6 # px, arrowheads of the speed and feed arrows


class ToolView(QWidget):
    """
    Side view of a tool in an HSK-C 32 holder with an ER16 collet (like Kennametal HSK32CER16060M).
    The cutting part of the tool is yellow, the shank gray. Units are mm, y points down
    and 0 is the face of the HSK flange (contact face of the spindle nose).
    """
    holder_length = 60 # gauge length: from the flange face to the front of the collet nut

    # holder outline as (y, half width). HSK 32 (ISO 12164-1): hollow taper Ø24.007 at the face, 1:10 on the
    # diameter, 16 long; flange Ø32 with the V-groove; then the body of the collet chuck up to the nut
    _taper = [(-16, 10.6), (-15.4, 11.2), (0, 12.0)]
    _flange = [(0, 16), (2.5, 16), (4.5, 13.5), (5.5, 13.5), (7.5, 16), (10, 16), (10, 12.5)]
    _body_half_width = 12.5 # Ø25 between flange and nut
    nut_height = 17.5 # ER16 collet nut, Ø32
    nut_half_width = 16
    collet_half_width = 8.5 # front of the ER16 collet (Ø17), visible inside the nut
    collet_depth = 25 # how far the shank reaches into the collet (ER16 collets are 27.5 long)
    _width = 16 # half width of the widest part (flange and nut), for the layout and the dimension lines
    # the body is drawn shortened: the part between these heights is left out and marked with a break line,
    # everything below moves up (the dimensions keep their real values)
    _break = (18, 34)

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
        body = [(nut_top + 1, self._body_half_width)] # into the nut, which is drawn over it
        n = self.nut_half_width
        nut = [(nut_top, n - 1), (nut_top + 1, n), (self.holder_length - 2.5, n), (self.holder_length, n - 2.5)]
        return self._taper + self._flange + body, nut

    def drawn(self, y):
        # height in the shortened drawing of the real height y
        start, end = self._break
        return y if y <= start else start if y <= end else y - (end - start)

    def geometry(self):
        # (diameter, cutter length, y of the tip), the length is measured from the flange face to the tip
        d = max(self.tool.values["diameter"], 0.1)
        cutter = max(self.tool.values["cutter_length"], 0)
        return d, cutter, self.tool.values["length"]

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(Colors.canvas)) # same as the lists next to it
        if self.tool is None:
            return
        d, cutter, tip = self.geometry()

        # fit the drawing into the widget, the dimension texts get a margin in pixels
        top = self._taper[0][0]
        bottom = self.drawn(max(tip, self.holder_length))
        left = -max(self._width + 10, d / 2 + 2) # out to the dimension lines
        right = max(self._width, d / 2) + 24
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

        r = d / 2
        shank = self.tool.shank_diameter or d # above the cutting part
        rs = shank / 2
        rc = min(max(self.tool.corner_radius, 0.0), r, cutter) # corner radius at the tip
        values = self.tool.values
        step = min(max(values["step_z"], 0), tip) # a pass, at most up to the flange
        engaged = None # (width, depth) of the cutting cross-section
        if self.key == "cutting_area":
            depth = min(step, cutter) if min(step, cutter) > 0 else min(1.0, d)
            engaged = (min(max(values["cutting_area"], 0) / depth, d), depth)
        visible = (max(tip - cutter, self.holder_length) + tip) / 2 # middle of the cutter below the collet nut
        x_cutter = max(r, self.nut_half_width) + 6 # dimension line of the cutter length
        x_step = -r - 4

        # in real heights, twice: the part above the break and the part below it, moved up
        break_start, break_end = self._break
        for clip, shift in ((QRectF(-1000, -1000, 2000, 1000 + break_start), 0),
                            (QRectF(-1000, break_end, 2000, 1000 + max(tip, self.holder_length)),
                             break_end - break_start)):
            painter.save()
            painter.translate(0, -shift)
            painter.setClipRect(clip)
            # tool first, the holder covers the clamped part of the shank
            painter.setPen(outline)
            painter.setBrush(self.color_shank)
            shank_top = self.holder_length - self.collet_depth
            if tip - cutter > shank_top:
                painter.drawRect(QRectF(-rs, shank_top, shank, tip - cutter - shank_top))
            cutter_path = self.cutter_path(r, tip, cutter, rc, self.tool.taper())
            painter.setBrush(self.color_cutter)
            painter.drawPath(cutter_path)
            # flutes as diagonal lines
            painter.save()
            painter.setClipPath(cutter_path, Qt.IntersectClip)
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
            front = shank if tip - cutter > self.holder_length - 1.5 else d # in the collet: shank or cutter
            painter.drawRect(QRectF(-front / 2, self.holder_length - 1.5, front, 1.5))

            # the selected value on the cutter: its outline, the depth of a pass or the engaged cross-section
            painter.save()
            painter.setClipRect(QRectF(left, self.holder_length, right - left, tip + 10), Qt.IntersectClip) # not into the nut
            painter.setBrush(Qt.NoBrush)
            if self.key == "diameter":
                painter.setPen(self.pen("diameter"))
                painter.drawLine(QPointF(-r, tip - cutter), QPointF(-r, tip))
                painter.drawLine(QPointF(r, tip - cutter), QPointF(r, tip))
            elif self.key in ("cutter_length", "flank_angle"):
                painter.setPen(self.pen(self.key))
                painter.drawPath(cutter_path)
            elif self.key == "corner_radius" and rc > 0:
                painter.setPen(self.pen("corner_radius"))
                painter.drawArc(QRectF(-r, tip - 2 * rc, 2 * rc, 2 * rc), 180 * 16, 90 * 16)
                painter.drawArc(QRectF(r - 2 * rc, tip - 2 * rc, 2 * rc, 2 * rc), 270 * 16, 90 * 16)
            elif self.key == "shank_diameter":
                painter.setPen(self.pen("shank_diameter"))
                painter.drawLine(QPointF(-rs, self.holder_length - 2), QPointF(-rs, tip - cutter))
                painter.drawLine(QPointF(rs, self.holder_length - 2), QPointF(rs, tip - cutter))
            elif self.key == "step_z" and step > 0:
                painter.setPen(self.pen("step_z"))
                painter.setBrush(HIGHLIGHT_STRONG)
                painter.save()
                painter.setClipPath(cutter_path, Qt.IntersectClip) # the pass follows the rounded tip
                painter.drawRect(QRectF(-r, tip - step, d, step))
                painter.restore()
            elif self.key == "cutting_area":
                width, depth = engaged
                painter.setPen(self.pen("cutting_area"))
                painter.setBrush(HIGHLIGHT_STRONG)
                painter.drawRect(QRectF(r - width, tip - depth, width, depth)) # beside the material on the right
            painter.restore()

            # dimensions: length on the left, cutter length on the right, diameter below the tip, a pass left of the tool
            x = -self._width - 8
            painter.setPen(self.pen("length"))
            painter.drawLine(QPointF(-self._width - 1, 0), QPointF(x - 2, 0))
            painter.drawLine(QPointF(-r - 1, tip), QPointF(x - 2, tip))
            painter.drawLine(QPointF(x, 0), QPointF(x, tip))
            x = x_cutter
            painter.setPen(self.pen("cutter_length"))
            painter.drawLine(QPointF(max(r, rs) + 1, tip - cutter), QPointF(x + 2, tip - cutter))
            painter.drawLine(QPointF(r + 1, tip), QPointF(x + 2, tip))
            painter.drawLine(QPointF(x, tip - cutter), QPointF(x, tip))
            if self.key == "step_z":
                painter.setPen(self.pen("step_z"))
                painter.drawLine(QPointF(-r, tip - step), QPointF(x_step - 1, tip - step))
                painter.drawLine(QPointF(x_step, tip - step), QPointF(x_step, tip))
            painter.restore()
        # the break line across the body
        w = self._body_half_width + 1
        path = QPainterPath(QPointF(-w, break_start))
        path.cubicTo(QPointF(-w / 2, break_start - 3), QPointF(-w / 4, break_start + 3), QPointF(0, break_start))
        path.cubicTo(QPointF(w / 4, break_start - 3), QPointF(w / 2, break_start + 3), QPointF(w, break_start))
        painter.setPen(outline)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)

        # texts and arrows in pixels, a font scaled down to mm renders badly
        to_screen = painter.transform()
        painter.resetTransform()
        def screen(x, y):
            # pixel position of a point given in real heights
            return to_screen.map(QPointF(x, self.drawn(y)))
        font = QFont()
        font.setPixelSize(12)
        painter.setFont(font)
        def text(key, rect, align, string):
            painter.setPen(HIGHLIGHT if key == self.key else QColor("#202020"))
            painter.drawText(rect, align, string)
        p = to_screen.map(QPointF(-self._width - 8, self.drawn(tip) / 2)) # the middle of the drawn line
        text("length", QRectF(p.x() - 64, p.y() - 10, 60, 20), Qt.AlignRight | Qt.AlignVCenter, f"{tip:g}")
        p = to_screen.map(QPointF(x_cutter, (self.drawn(tip - cutter) + self.drawn(tip)) / 2))
        text("cutter_length", QRectF(p.x() + 4, p.y() - 10, 60, 20), Qt.AlignLeft | Qt.AlignVCenter, f"{cutter:g}")
        p = screen(0, tip)
        text("diameter", QRectF(p.x() - 40, p.y() + 3, 80, 16), Qt.AlignHCenter | Qt.AlignTop, f"Ø{d:g}")
        left = screen(-r, 0).x() # the left side of the tool on the screen
        if self.key == "step_z":
            p = screen(x_step, tip - step / 2)
            text("step_z", QRectF(p.x() - 84, p.y() - 10, 80, 20), Qt.AlignRight | Qt.AlignVCenter, f"{step:g}")
        elif engaged is not None:
            p = screen(-r, tip - engaged[1] / 2)
            text("cutting_area", QRectF(p.x() - 124, p.y() - 10, 118, 20), Qt.AlignRight | Qt.AlignVCenter,
                 f"{values['cutting_area']:g} mm²")
        elif self.key == "corner_radius":
            p = screen(-r, tip - rc)
            text("corner_radius", QRectF(p.x() - 124, p.y() - 10, 118, 20), Qt.AlignRight | Qt.AlignVCenter,
                 f"R{self.tool.corner_radius:g}")
        elif self.key == "shank_diameter":
            y = (self.holder_length + max(tip - cutter, self.holder_length)) / 2 # the visible part of the shank
            p = screen(-rs, y)
            text("shank_diameter", QRectF(p.x() - 124, p.y() - 10, 118, 20), Qt.AlignRight | Qt.AlignVCenter,
                 tr("shank Ø{diameter}").format(diameter=f"{shank:g}"))
        elif self.key == "tooth_count":
            p = screen(-r, visible)
            text("tooth_count", QRectF(p.x() - 124, p.y() - 10, 118, 20), Qt.AlignRight | Qt.AlignVCenter,
                 tr("{count} teeth").format(count=int(values['tooth_count'])))
        elif self.key == "feed_per_tooth":
            # the tool moves sideways: an arrow pointing away from it
            y = screen(0, visible).y()
            start, end = QPointF(left - 6, y), QPointF(left - 46, y)
            self.arrow(painter, start, end)
            text("feed_per_tooth", QRectF(end.x() - 124, y - 10, 120, 20), Qt.AlignRight | Qt.AlignVCenter,
                 tr("{feed} mm per tooth").format(feed=f"{values['feed_per_tooth']:g}"))
        elif self.key == "cutting_speed":
            # the cutting edge turns: an arrow around the front of the cutter
            y = screen(0, visible).y()
            right = screen(r, 0).x()
            painter.setPen(self.pen("cutting_speed"))
            painter.setBrush(Qt.NoBrush)
            ellipse = QRectF(left - 8, y - 7, right - left + 16, 14)
            painter.drawArc(ellipse, 180 * 16, 180 * 16) # the half in front, from left to right
            self.arrow(painter, QPointF(right + 4, y + 3), QPointF(right + 8, y), shaft = False)
            text("cutting_speed", QRectF(left - 130, y - 10, 120, 20), Qt.AlignRight | Qt.AlignVCenter,
                 f"{values['cutting_speed']:g} m/min")

    @staticmethod
    def cutter_path(r, tip, cutter, rc, taper):
        # outline of the cutting part, the corners at the tip rounded with rc, narrower towards the top with a taper
        upper = max(r - cutter * taper, 0.1)
        path = QPainterPath(QPointF(-upper, tip - cutter))
        path.lineTo(upper, tip - cutter)
        path.lineTo(r, tip - rc)
        if rc > 0:
            path.arcTo(QRectF(r - 2 * rc, tip - 2 * rc, 2 * rc, 2 * rc), 0, -90)
        path.lineTo(-r + rc, tip)
        if rc > 0:
            path.arcTo(QRectF(-r, tip - 2 * rc, 2 * rc, 2 * rc), 270, -90)
        path.closeSubpath()
        return path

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
