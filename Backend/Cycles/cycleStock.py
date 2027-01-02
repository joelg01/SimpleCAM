import numpy as np
from PySide6.QtGui import QBrush, QColor, QPen, Qt

from Backend import cycleIcon, sketch
from Backend.cycle import Cycle, CycleError
from Backend.rotaryFrame import IDENTITY
from Backend.stock import SHAPES, Stock, cross_axes
from Backend.i18n import tr


CURRENT_ZERO = "CURRENT" # WORK_ZERO: the job doesn't change the zero of the machine
DATUMS = 20 # saved zeros of the machine to choose from


class CycleStock(Cycle):
    """
    The raw material, always the first entry of the program. Each further one begins another operation (the part clamped
    again, e.g. turned over): the cycles below it up to the next stock mill this one, in a job of their own. It isn't a
    macro: it is saved in the program file and shown in the views, nothing of it is written into the job for the machine.
    """
    name = tr("Stock")
    code = "Stock"
    color = (150, 160, 175) # gray, like the 3D view
    starts_operation = True
    other = True
    bool_params = ["AUTO", "DATUM_AUTO"]
    DATUM = ("DATUM_X", "DATUM_Y", "DATUM_Z")
    material_params = ["MATERIAL"]
    choice_params = {"SHAPE": [(tr("Block"), "BLOCK"), (tr("Cylinder along X"), "CYLINDER_X"),
                               (tr("Cylinder along Y"), "CYLINDER_Y"), (tr("Cylinder along Z"), "CYLINDER_Z")],
                     "WORK_ZERO": [(tr("Current one"), CURRENT_ZERO)] + [
                         (tr("Datum {number}").format(number=n), str(n)) for n in range(1, DATUMS + 1)]}
    SIZE_KEYS = (("X_MIN", "X_SIZE"), ("Y_MIN", "Y_SIZE"), None) # per axis (start, size), Z has top and bottom
    _default_params = {
        "MATERIAL": [tr("Material"), ""],
        "WORK_ZERO": [tr("Work Zero"), CURRENT_ZERO],
        "SHAPE": [tr("Shape"), "BLOCK"],
        "AUTO": [tr("Size from Cycles"), 1],
        "X_MIN": [tr("X Start"), 0.0],
        "Y_MIN": [tr("Y Start"), 0.0],
        "X_SIZE": [tr("X Size"), 100.0],
        "Y_SIZE": [tr("Y Size"), 100.0],
        "Z_TOP": [tr("Z Top"), 0.0],
        "Z_BOTTOM": [tr("Z Bottom"), -20.0],
        "DATUM_AUTO": [tr("Center on Table"), 1],
        "DATUM_X": [tr("Datum X"), 0.0],
        "DATUM_Y": [tr("Datum Y"), 0.0],
        "DATUM_Z": [tr("Datum Z"), 0.0],
    }
    description = (tr('The raw material shown in the 3D view, the program begins with one. **It doesn\'t move the '
                   'machine.** Add the machining with "Add Cycle". **Another Stock ("Add Other") begins a new operation**, '
                   'e.g. for the part turned over: the cycles below it mill this stock, with their own zero, tool change '
                   'and job. It starts as the full raw material, without what the operation before has milled.'))
    _hints = {
        "MATERIAL": tr("Material: what the program cuts, one of the materials of the tool database (Prepare). **Every tool "
                    "change writes the cutting data of its tool in this material** into the job, so the job "
                    "doesn't depend on the tool data stored on the machine."),
        "WORK_ZERO": tr("Work Zero: the zero the machine uses for this operation. **Datum 1, 2, ... is a zero saved on the "
                        "machine**, the job loads it before it moves. Save it once the part is clamped: on the Machine page "
                        "set X, Y and Z to 0 at the zero of the part, then press Save beside that Datum number. So every "
                        "operation can have its own part and zero. **Current one: the zero the machine has when the job starts.**"),
        "SHAPE": tr("Shape: a block, or a round bar along X, Y or Z. **A cylinder fills the box of the values below**: "
                    "its diameter is the size across its axis, the two sizes across it change together, and its length "
                    "is the size along it. With Size from Cycles the cylinder goes around the box of the cycles."),
        "AUTO": tr("Size from Cycles: the block around all cycles with a margin of 5 mm, cycles after a Rotate Axes don't count. "
                "**Typing a value below switches it off** and defines the stock, so does **Size from Part** around an "
                "imported STEP part."),
        "X_MIN": tr("X Start: X position of the corner of the stock, in workpiece coordinates."),
        "Y_MIN": tr("Y Start: Y position of the corner of the stock, in workpiece coordinates."),
        "X_SIZE": tr("X Size: length of the stock in X, from X Start in the positive direction."),
        "Y_SIZE": tr("Y Size: length of the stock in Y, from Y Start in the positive direction."),
        "Z_TOP": tr("Z Top: height of the top of the stock. With the zero on top of the stock it is 0."),
        "Z_BOTTOM": tr("Z Bottom: height of the bottom of the stock, negative with the zero on top. "
                    "A cut that reaches it leaves a hole through the stock in the 3D view."),
        "DATUM_AUTO": tr("Center on Table: the stock stands **with the middle of its underside on the workpiece point** of the machine model (Settings > Edit Machine Model), Datum X, Y and Z show where the zero is then. **Typing a datum switches it off** and places the part there. Only for the simulation."),
        "DATUM_X": tr("Datum X: where the **workpiece zero** is on the machine, measured in X **from the workpiece point of the machine model** on the table. Only for the simulation, **it isn't sent to the machine**."),
        "DATUM_Y": tr("Datum Y: where the **workpiece zero** is on the machine, measured in Y **from the workpiece point of the machine model** on the table. Only for the simulation, **it isn't sent to the machine**."),
        "DATUM_Z": tr("Datum Z: height of the **workpiece zero above the workpiece point of the machine model**, usually the table. **With the zero on top of the stock it is the thickness of the stock** (plus what lies under it), 0 puts the zero on the table. Only for the simulation, **it isn't sent to the machine**."),
    }

    block = None # the Stock the views show, set by Program.sync_stock. None: there is no stock to show
    machine_zero = None # the axis positions of the machine model for the datum, set there too. None without a model

    def sketch_xy(self):
        return [sketch.Line([(-4, 0), (100, 0)], "axis"), sketch.Line([(0, -4), (0, 66)], "axis"),
                sketch.Text((105, 0), "X"), sketch.Text((0, 71), "Y"),
                sketch.Area([(10, 10), (90, 10), (90, 60), (10, 60)], "stock", ("AUTO",)),
                sketch.Point((10, 10), ("X_MIN", "Y_MIN")), sketch.Point((0, 0), ("DATUM_X", "DATUM_Y")),
                sketch.Dim((10, 10), (90, 10), ("X_SIZE",), -6),
                sketch.Dim((90, 10), (90, 60), ("Y_SIZE",), -6)]

    def sketch_xz(self):
        return [sketch.Area([(10, -30), (90, -30), (90, 0), (10, 0)], "stock", ("AUTO",)),
                sketch.Line([(-4, 0), (100, 0)], "axis"), sketch.Text((2, 7), "Z0"),
                sketch.Line([(10, 0), (90, 0)], "edge", ("Z_TOP",)),
                sketch.Line([(10, -30), (90, -30)], "edge", ("Z_BOTTOM",)),
                sketch.Dim((96, 0), (96, -30), ("Z_BOTTOM",)), sketch.Point((0, 0), ("DATUM_Z",))]

    def paint_rect(self, scene, x, y, width, height, highlight, round_shape = False):
        # round_shape: the end of a cylinder, the ellipse in the rectangle
        pen = QPen(Qt.black)
        pen.setCosmetic(True)
        brush = QBrush(QColor(*self.color, self.helper.set_transparency(highlight)))
        (scene.addEllipse if round_shape else scene.addRect)(x, y, width, height, pen, brush)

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
                            self.block.x_size, self.block.y_size, highlight, self.block.shape == "CYLINDER_Z")

    def paint_xz(self, scene, tool_radius, highlight = False):
        if self.block is not None:
            self.paint_rect(scene, self.block.x_min, -self.block.z_top, self.block.x_size,
                            self.block.z_top - self.block.z_bottom, highlight, self.block.shape == "CYLINDER_Y")

    def summary(self):
        # its size and the zero it uses
        datum = self.saved_datum()
        datum = "" if datum is None else tr("Datum {number}").format(number=datum)
        if self.block is None:
            return datum
        sizes = (self.block.x_size, self.block.y_size, self.block.z_top - self.block.z_bottom)
        return "  ".join(filter(None, (" × ".join(f"{round(float(size), 2):g}" for size in sizes), datum)))

    def shape(self):
        shape = str(self.params["SHAPE"][1])
        return shape if shape in SHAPES else "BLOCK"

    def cross_keys(self):
        # the (start, size) keys of the two axes across a cylinder, empty for a block (Z has no size of its own)
        axis = Stock(shape=self.shape()).axis()
        return [] if axis is None else [self.SIZE_KEYS[i] for i in cross_axes(axis)]

    def round_off(self, changed):
        # a cylinder stays round: the other size across it becomes the changed one, from its start (a typed start
        # stays). changed None: after the shape changed, both become the smaller one around the middle of the block
        keys = self.cross_keys()
        sizes = []
        for pair in keys:
            if pair is None:
                sizes.append(self.value("Z_TOP") - self.value("Z_BOTTOM"))
            else:
                sizes.append(self.value(pair[1]))
        if len(keys) != 2:
            return
        if changed is None:
            size = min(sizes)
        else:
            size = next((sizes[i] for i, pair in enumerate(keys) if pair is not None and changed in pair[1:]), None)
            if size is None and changed in ("Z_TOP", "Z_BOTTOM") and None in keys:
                size = sizes[keys.index(None)]
            if size is None:
                return
        for pair, old in zip(keys, sizes):
            if old == size:
                continue
            if pair is None: # Z keeps its top (the zero is usually on it) unless the bottom was typed
                if changed == "Z_BOTTOM":
                    self.params["Z_TOP"][1] = round(self.value("Z_BOTTOM") + size, 3)
                else:
                    self.params["Z_BOTTOM"][1] = round(self.value("Z_TOP") - size, 3)
            else:
                start, length = pair
                if changed is None: # a new shape: inside the old block, around its middle
                    self.params[start][1] = round(self.value(start) + (old - size) / 2, 3)
                self.params[length][1] = round(size, 3)

    def auto(self):
        return bool(self.params["AUTO"][1])

    def update_parameter(self, key, value):
        super().update_parameter(key, value)
        if key in self.DATUM:
            self.params["DATUM_AUTO"][1] = 0 # a typed datum places the part
        elif key not in ("AUTO", "DATUM_AUTO", "MATERIAL", "SHAPE", "WORK_ZERO"):
            self.params["AUTO"][1] = 0 # a typed value means a defined stock
        if key == "SHAPE" or key in [k for _, k, _ in Stock.fields]:
            try:
                self.round_off(None if key == "SHAPE" else key)
            except (TypeError, ValueError):
                pass # an unreadable value, its error shows

    def derived_params(self):
        size = [key for _, key, _ in Stock.fields] if self.auto() else []
        # the sizes across a cylinder follow each other
        across = [key for pair in self.cross_keys() for key in (pair or ("Z_TOP", "Z_BOTTOM"))]
        return size + [key for key in across if key not in size] + (list(self.DATUM) if self.centered() else [])

    def centered(self):
        return bool(self.params["DATUM_AUTO"][1])

    def saved_datum(self):
        # number of the zero saved on the machine that the job loads, None: the one the machine has
        value = str(self.params["WORK_ZERO"][1])
        return int(value) if value.isdecimal() and int(value) > 0 else None

    def zero_lines(self):
        # the lines of the job that make it active. The axes have to be at 0, Rotate_Axes would bring the old zero back
        datum = self.saved_datum()
        return [] if datum is None else ["Reset_Rotation", f"Load_Saved_Coord_Sys DAT={datum}"]

    def datum(self):
        # the workpiece zero, measured from the workpiece point of the machine model
        return [self.value(key) for key in self.DATUM]

    def center_datum(self):
        # puts the middle of the underside of the block on the workpiece point
        block = self.block
        values = (0, 0, 0) if block is None else (-block.x_min - block.x_size / 2, -block.y_min - block.y_size / 2,
                                                  -block.z_bottom)
        for key, value in zip(self.DATUM, values):
            self.params[key][1] = round(float(value), 3) + 0.0 # no -0.0

    def hint(self, key):
        text = super().hint(key)
        if key in self.DATUM and self.machine_zero is not None:
            x, y, z = self.machine_zero
            text += "\n" + tr("On the machine model this is the machine coordinate X {x}, Y {y}, Z {z} (without the length of "
                              "the tool).").format(x=f"{x:g}", y=f"{y:g}", z=f"{z:g}")
        return text

    def frame_after(self, frame):
        return IDENTITY # the part is clamped again, with all axes at 0

    def tool_after(self, tool_number):
        return None # the job of an operation runs on its own, it has to choose its tool

    def fit(self, points, side, top, bottom):
        # a defined stock around points (n, 3) with these margins. A cylinder goes around them with the one at the sides,
        # its axis through the middle of their box
        low, high = points.min(axis=0), points.max(axis=0)
        margin_low, margin_high = np.array([side, side, bottom]), np.array([side, side, top])
        axis = Stock(shape=self.shape()).axis()
        if axis is not None:
            across = list(cross_axes(axis))
            middle = (low[across] + high[across]) / 2
            radius = np.linalg.norm(points[:, across] - middle, axis=1).max()
            low[across], high[across] = middle - radius, middle + radius
            margin_low[across] = margin_high[across] = side
        low, high = low - margin_low, high + margin_high
        self.params["AUTO"][1] = 0
        self.set_block(Stock(low[0], low[1], high[0] - low[0], high[1] - low[1], high[2], low[2], self.shape()))

    def material(self):
        return str(self.params["MATERIAL"][1])

    def stock(self):
        # the defined Stock, None while the size comes from the cycles
        if self.auto():
            return None
        return Stock(*(self.value(key) for _, key, _ in Stock.fields), shape=self.shape())

    def set_block(self, stock):
        # shows the values of stock in the parameters, doesn't change whether it is defined
        for name, key, _ in Stock.fields:
            self.params[key][1] = round(float(getattr(stock, name)), 3)

    def errors(self, tool):
        errors = []
        if self.saved_datum() is None and self.params["WORK_ZERO"][1] != CURRENT_ZERO:
            errors.append(CycleError(tr("The work zero must be one of the list."), "WORK_ZERO"))
        if self.auto():
            return errors
        if str(self.params["SHAPE"][1]) not in SHAPES:
            errors.append(CycleError(tr("The shape must be one of the list."), "SHAPE"))
        for key in ("X_SIZE", "Y_SIZE"):
            if self.value(key) <= 0:
                errors.append(CycleError(tr("{parameter} ({value}) must be larger than 0.").format(
                    parameter=self.params[key][0], value=f"{self.value(key):g}"), key))
        if self.value("Z_TOP") <= self.value("Z_BOTTOM"):
            errors.append(CycleError(tr("Z Top ({top}) must be above Z Bottom ({bottom}).").format(
                top=f"{self.value('Z_TOP'):g}", bottom=f"{self.value('Z_BOTTOM'):g}"), "Z_BOTTOM"))
        return errors
