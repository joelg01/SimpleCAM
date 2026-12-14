from PySide6.QtCore import QPointF
from PySide6.QtGui import QPen, QColor, QBrush, QPainterPath, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import Disk
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError, SizeHandle
from Backend.i18n import tr


class CycleMillCircularStem(Cycle):
    name = tr("Circular Stem")
    moves = staticmethod(cycleMoves.mill_circular_stem)
    code = "Mill_Circular_Stem"
    color = (38, 160, 255) # light blue
    _default_params = {
        "X_START": [tr("X Middle Position"), 0],
        "Y_START": [tr("Y Middle Position"), 0],
        "DIAMETER": [tr("Stem Diameter"), 10],
        "Z": [tr("Z Position"), 5],
        "STOCK_XY": [tr("Stock in XY"), 5],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    _points = [("X_START", "Y_START")]
    description = tr('Mills around a round stem so that it remains standing. The material is removed in a ring Stock in XY wide around the stem.')
    _hints = {
        'X_START': tr('Center of the stem.'),
        'Y_START': tr('Center of the stem.'),
        'DIAMETER': tr('Stem Diameter: diameter of the finished stem.'),
        'STOCK_XY': tr('Stock in XY: width of the ring around the stem that gets removed, **measured from the stem outwards**.'),
    }

    def sketch_xy(self):
        stem = sketch.circle(0, 0, 10)
        return [sketch.Area([(-30, -30), (30, -30), (30, 30), (-30, 30)], "stock"),
                sketch.Area(sketch.circle(0, 0, 22), "cut", ("STOCK_XY",)),
                sketch.Area(stem, "stock"),
                sketch.Line(stem, "wall"),
                sketch.Point((0, 0), ("X_START", "Y_START")),
                sketch.Dim((-10, 0), (10, 0), ("DIAMETER",), -26),
                sketch.Dim((10, 0), (22, 0), ("STOCK_XY",))]

    def sketch_xz(self):
        return sketch.side_view("stem")

    def errors(self, tool):
        errors = self.stock_z_errors(tool, minimum=False)
        if self.value("STOCK_XY") < 0.1:
            errors.append(CycleError(tr("Stock in XY ({value}) must be at least 0.1.").format(value=f"{self.value('STOCK_XY'):g}"), "STOCK_XY"))
        errors += self.finish_errors(tool)
        return errors

    def cut_shape(self, tool_radius):
        r_stem = self.value("DIAMETER") / 2
        return Disk(self.value("X_START"), self.value("Y_START"), r_stem + self.value("STOCK_XY"), r_stem)

    def paint_icon(self, painter):
        # a ring of removed material around the stem that stays
        c = cycleIcon.CENTER
        cycleIcon.area(painter, self.color, None)
        painter.drawEllipse(QPointF(c, c), 7, 7)
        painter.setBrush(QColor(150, 160, 175)) # the stock gray
        painter.setPen(cycleIcon.pen(cycleIcon.WALL))
        painter.drawEllipse(QPointF(c, c), 3.5, 3.5)

    def size_handles(self):
        # the stem on the right, the ring of material around it further out
        center = (self.value("X_START"), self.value("Y_START"))
        return [SizeHandle("DIAMETER", center, (1.0, 0.0), 2),
                SizeHandle("STOCK_XY", center, (1.0, 0.0), 1, self.value("DIAMETER") / 2)]

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        r_stem = self.params["DIAMETER"][1] / 2
        r_out = r_stem + self.params["STOCK_XY"][1]
        transparency = self.helper.set_transparency(highlight)

        # removed material: ring between the stem and the outer stock
        ring = QPainterPath()
        ring.addEllipse(x - r_out, y - r_out, 2 * r_out, 2 * r_out)
        ring.addEllipse(x - r_stem, y - r_stem, 2 * r_stem, 2 * r_stem)
        ring_item = scene.addPath(ring)
        ring_item.setBrush(QBrush(QColor(*self.color, transparency)))
        ring_pen = QPen(Qt.black)
        ring_pen.setCosmetic(True)
        ring_item.setPen(ring_pen)

        # stem contour
        pen = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(2)
        scene.addEllipse(x - r_stem, y - r_stem, 2 * r_stem, 2 * r_stem, pen)

    def paint_xz(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        r_stem = self.params["DIAMETER"][1] / 2
        stock_xy = self.params["STOCK_XY"][1]
        transparency = self.helper.set_transparency(highlight)

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        # removed material on both sides of the stem
        for x_left in (x - r_stem - stock_xy, x + r_stem):
            rect = QGraphicsRectItem(0, 0, stock_xy, stock_z)
            rect.setPos(x_left, z)
            rect.setBrush(QBrush(QColor(*self.color, transparency)))
            rect.setPen(pen)
            scene.addItem(rect)
