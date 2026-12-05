from PySide6.QtGui import QBrush, QColor, QPen, Qt

from Backend import cycleIcon, sketch
from Backend.cycle import Cycle, CycleError
from Backend.stock import COMMENT_PREFIX, MATERIAL_PREFIX, Stock


class CycleStock(Cycle):
    """
    The raw material of the program, always the first entry of the program. It isn't a macro: a defined
    stock is saved as a comment line, for the 3D view only. Nothing is written while the size comes from the cycles.
    """
    name = "Stock"
    code = COMMENT_PREFIX.strip()
    color = (150, 160, 175) # gray, like the 3D view
    pinned = True
    bool_params = ["AUTO"]
    material_params = ["MATERIAL"]
    _default_params = {
        "MATERIAL": ["Material", ""],
        "AUTO": ["Size from Cycles", 1],
        "X_MIN": ["X Start", 0.0],
        "Y_MIN": ["Y Start", 0.0],
        "X_SIZE": ["X Size", 100.0],
        "Y_SIZE": ["Y Size", 100.0],
        "Z_TOP": ["Z Top", 0.0],
        "Z_BOTTOM": ["Z Bottom", -20.0],
    }
    description = ('The raw material shown in the 3D view, always the first entry of the program. **It doesn\'t move the '
                   'machine.** Add the machining with "Add Cycle". A defined stock is kept in the file by "Save Program".')
    _hints = {
        "MATERIAL": "Material: what the program cuts, one of the materials of the tool database (Prepare). **Every tool "
                    "change writes the cutting data of its tool in this material** into the program, so the program "
                    "doesn't depend on the tool data stored on the machine. Saved as a comment line.",
        "AUTO": "Size from Cycles: the block around all cycles with a margin of 5 mm, cycles after a Rotate Axes don't count. "
                "**Typing a value below switches it off** and defines the stock.",
        "X_MIN": "X Start: X position of the corner of the stock, in workpiece coordinates.",
        "Y_MIN": "Y Start: Y position of the corner of the stock, in workpiece coordinates.",
        "X_SIZE": "X Size: length of the stock in X, from X Start in the positive direction.",
        "Y_SIZE": "Y Size: length of the stock in Y, from Y Start in the positive direction.",
        "Z_TOP": "Z Top: height of the top of the stock. With the zero on top of the stock it is 0.",
        "Z_BOTTOM": "Z Bottom: height of the bottom of the stock, negative with the zero on top. "
                    "A cut that reaches it leaves a hole through the stock in the 3D view.",
    }

    block = None # the Stock the views show, set by Program.sync_stock. None: there is no stock to show

    def sketch_xy(self):
        return [sketch.Line([(-4, 0), (100, 0)], "axis"), sketch.Line([(0, -4), (0, 66)], "axis"),
                sketch.Text((105, 0), "X"), sketch.Text((0, 71), "Y"),
                sketch.Area([(10, 10), (90, 10), (90, 60), (10, 60)], "stock", ("AUTO",)),
                sketch.Point((10, 10), ("X_MIN", "Y_MIN")),
                sketch.Dim((10, 10), (90, 10), ("X_SIZE",), -6),
                sketch.Dim((90, 10), (90, 60), ("Y_SIZE",), -6)]

    def sketch_xz(self):
        return [sketch.Area([(10, -30), (90, -30), (90, 0), (10, 0)], "stock", ("AUTO",)),
                sketch.Line([(-4, 0), (100, 0)], "axis"), sketch.Text((2, 7), "Z0"),
                sketch.Line([(10, 0), (90, 0)], "edge", ("Z_TOP",)),
                sketch.Line([(10, -30), (90, -30)], "edge", ("Z_BOTTOM",)),
                sketch.Dim((96, 0), (96, -30), ("Z_BOTTOM",))]

    def paint_rect(self, scene, x, y, width, height, highlight):
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        brush = QBrush(QColor(*self.color, self.helper.set_transparency(highlight)))
        scene.addRect(x, y, width, height, pen, brush)

    def paint_icon(self, painter):
        # a block: front, top and side face
        painter.setPen(cycleIcon.pen(cycleIcon.OUTLINE, 0.8))
        for points, light in (([(1, 5), (11, 5), (11, 15), (1, 15)], 100),
                              ([(1, 5), (5, 1), (15, 1), (11, 5)], 125),
                              ([(11, 5), (15, 1), (15, 11), (11, 15)], 85)):
            painter.setBrush(QColor(*self.color).lighter(light))
            painter.drawPolygon(cycleIcon.polygon(points))

    def paint_xy(self, scene, tool_radius, highlight = False):
        if self.block is not None:
            self.paint_rect(scene, self.block.x_min, -(self.block.y_min + self.block.y_size),
                            self.block.x_size, self.block.y_size, highlight)

    def paint_xz(self, scene, tool_radius, highlight = False):
        if self.block is not None:
            self.paint_rect(scene, self.block.x_min, -self.block.z_top, self.block.x_size,
                            self.block.z_top - self.block.z_bottom, highlight)

    def auto(self):
        return bool(self.params["AUTO"][1])

    def update_parameter(self, key, value):
        super().update_parameter(key, value)
        if key not in ("AUTO", "MATERIAL"):
            self.params["AUTO"][1] = 0 # a typed value means a defined stock

    def material(self):
        return str(self.params["MATERIAL"][1])

    def material_comment(self):
        # line of the program file, None without a material
        return MATERIAL_PREFIX + self.material() if self.material() else None

    def read_material(self, line):
        self.params["MATERIAL"][1] = line.removeprefix(MATERIAL_PREFIX).strip()

    def stock(self):
        # the defined Stock, None while the size comes from the cycles
        if self.auto():
            return None
        return Stock(*(self.value(key) for _, key, _ in Stock.fields))

    def set_block(self, stock):
        # shows the values of stock in the parameters, doesn't change whether it is defined
        for name, key, _ in Stock.fields:
            self.params[key][1] = round(float(getattr(stock, name)), 3)

    def read_comment(self, line):
        stock = Stock.from_comment(line)
        if stock is not None:
            self.set_block(stock)
            self.params["AUTO"][1] = 0

    def errors(self, tool):
        if self.auto():
            return []
        errors = []
        for key in ("X_SIZE", "Y_SIZE"):
            if self.value(key) <= 0:
                errors.append(CycleError(f"{self.params[key][0]} ({self.value(key):g}) must be larger than 0.", key))
        if self.value("Z_TOP") <= self.value("Z_BOTTOM"):
            errors.append(CycleError(f"Z Top ({self.value('Z_TOP'):g}) must be above Z Bottom "
                                     f"({self.value('Z_BOTTOM'):g}).", "Z_BOTTOM"))
        return errors
