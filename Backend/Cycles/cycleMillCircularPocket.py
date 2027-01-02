from PySide6.QtCore import QPointF
from PySide6.QtGui import QBrush, QColor, QPen, Qt
from PySide6.QtWidgets import QGraphicsRectItem

from Backend.cutShapes import Disk
from Backend import cycleIcon, sketch
from Backend import cycleMoves
from Backend.cycle import Cycle, CycleError, SizeHandle
from Backend.i18n import tr


class CycleMillCircularPocket(Cycle):
    name = tr("Circular Pocket")
    moves = staticmethod(cycleMoves.mill_circular_pocket)
    code = "Mill_Circular_Pocket"
    color = (38, 255, 202) # bright turquoise
    _default_params = {
        "X_START": [tr("X Middle Position"), 0],
        "Y_START": [tr("Y Middle Position"), 0],
        "DIAMETER": [tr("Diameter"), 0],
        "Z": [tr("Z Position"), 5],
        "STOCK_Z": [tr("Stock in Z"), 5],
        "HELIX_RATIO": [tr("Helix Ratio"), 0.6],
        "FINISH_ALLOWANCE": [tr("Finishing Allowance"), 0.1],
        "FINISH_PASSES": [tr("Finishing Passes"), 1],
    }
    _points = [("X_START", "Y_START")]
    description = tr('Mills a round pocket: plunges in a helix at the center, then spirals outwards to the diameter.')
    _hints = {
        'X_START': tr('Center of the pocket.'),
        'Y_START': tr('Center of the pocket.'),
        'DIAMETER': tr('Diameter: diameter of the finished pocket. **Must be larger than 2 × (helix radius + tool radius).**'),
        'HELIX_RATIO': tr('Helix Ratio: radius of the helix entry as a fraction of the tool radius (helix radius = tool radius × ratio). Larger values plunge more gently but need a larger pocket. **Above 0 and at most 1**, a larger helix leaves a post in the middle.'),
    }

    def sketch_xy(self):
        cut = sketch.circle(0, 0, 20)
        return [sketch.Area([(-30, -30), (30, -30), (30, 30), (-30, 30)], "stock"),
                sketch.Area(cut, "cut"),
                sketch.Line(cut, "wall"),
                sketch.Line(sketch.circle(0, 0, 5), "path", ("HELIX_RATIO",)),
                sketch.Point((0, 0), ("X_START", "Y_START")),
                sketch.Dim((-20, 0), (20, 0), ("DIAMETER",), -26)]

    def errors(self, tool):
        errors = self.stock_z_errors(tool)
        errors += self.finish_errors(tool)
        helix_errors = self.helix_errors(tool)
        errors += helix_errors
        if tool is not None and not helix_errors:
            r_tool = tool.values["diameter"] / 2
            r_helix = round(r_tool * self.value("HELIX_RATIO"), 2)
            r_pocket = self.value("DIAMETER") / 2
            inside = r_helix + r_tool + self.finish_allowance(tool)
            if r_pocket - inside < 0.1:
                errors.append(CycleError(tr("Diameter / 2 ({radius}) must be at least 0.1 larger than helix radius + "
                                            "tool radius + Finishing Allowance ({inside}), the diameter at least "
                                            "{minimum}.").format(radius=f"{r_pocket:g}", inside=f"{inside:g}",
                                                                 minimum=f"{2 * inside + 0.2:g}"), "DIAMETER"))
        return errors

    def cut_shape(self, tool_radius):
        return Disk(self.value("X_START"), self.value("Y_START"), self.value("DIAMETER") / 2)

    def paint_icon(self, painter):
        cycleIcon.area(painter, self.color)
        painter.drawEllipse(QPointF(cycleIcon.CENTER, cycleIcon.CENTER), 6.5, 6.5)

    def size_handles(self):
        return [SizeHandle("DIAMETER", (self.value("X_START"), self.value("Y_START")), (1.0, 0.0), 2)]

    def paint_xy(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        y = -self.params["Y_START"][1]
        d = self.params["DIAMETER"][1]
        transparency = self.helper.set_transparency(highlight)
        circle = scene.addEllipse(-0.5 * d,-0.5 * d, d, d)
        brush = QBrush(QColor(*self.color, transparency))
        pen  = QPen(Qt.red)
        pen.setCosmetic(True)
        pen.setWidth(2)
        circle.setPen(pen)
        circle.setBrush(brush)
        circle.setPos(x, y)

    def paint_xz(self, scene, tool_radius, highlight = False):
        x = self.params["X_START"][1]
        z = -self.params["Z"][1]
        stock_z = -self.params["STOCK_Z"][1]
        d = self.params["DIAMETER"][1]
        transparency = self.helper.set_transparency(highlight)
        rect = QGraphicsRectItem(0, 0, d, stock_z)
        rect.setPos(x - 0.5 * d, z)

        brush = QBrush(QColor(*self.color, transparency))
        rect.setBrush(brush)

        pen  = QPen(Qt.black)
        pen.setCosmetic(True)
        rect.setPen(pen)

        scene.addItem(rect)
