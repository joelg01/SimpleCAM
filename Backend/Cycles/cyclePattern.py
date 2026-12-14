import copy

import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import Qt

from Backend import cycleIcon, sketch
from Backend.cutShapes import Union
from Backend.cycle import Cycle, CycleError
from Backend.i18n import tr


MAX_PREVIEW_COPIES = 400 # a typed count like 9999 must not freeze the views, the machine still gets the full count


class PatternMixin:
    """
    Repeats one cycle: the job has the moves of the repeated cycle once per copy. The parameters of the repeated
    cycle share the list of the pattern, so they are edited and saved in one line.
    Only a mixin: Cycle.__subclasses__() finds only direct subclasses, and each pattern has to be one.
    """
    pattern = True
    short_name = ""
    extra_points = [] # the reference point of the pattern, it moves with shift/rotate besides the points of the repeated cycle

    @staticmethod
    def inner_classes():
        # the cycles a pattern can repeat: those with a position
        return [cycle for cycle in Cycle.__subclasses__()
                if cycle._points and not (cycle.other or cycle.pinned or cycle.pattern)]

    def __init__(self, gcode = "", inner_class = None):
        self.inner = None
        super().__init__(gcode)
        if self.inner is None:
            self.set_inner(inner_class)

    def set_inner(self, inner_class):
        if inner_class is None:
            raise ValueError("A pattern needs a cycle with a position to repeat")
        self.inner = inner_class()
        self.params = {**self.params, **self.inner.params}
        self._points = self.extra_points + list(self.inner._points) # the reference point first, "rotate around start" uses it
        self.name = f"{self.short_name}: {self.inner.name}"

    def to_data(self):
        data = super().to_data()
        data["inner"] = self.inner.code
        return data

    @classmethod
    def new_from_data(cls, data):
        inner = next((inner for inner in cls.inner_classes() if inner.code == data.get("inner")), None)
        return cls(inner_class=inner)

    def create_gcode(self):
        return " ".join([self.code, f"CYCLE={self.inner.code}"] + [f"{key}={value[1]}" for key, value in self.params.items()])

    def hint(self, key):
        return self._hints.get(key) or self.inner.hint(key)

    def sketches(self, key):
        # the pattern's own parameters show the pattern (sketch_xy), the others the repeated cycle
        if key is not None and key not in type(self)._default_params:
            return self.inner.sketches(key)
        return [self.sketch_xy()]

    def errors(self, tool):
        return self.pattern_errors() + self.inner.errors(tool)

    def copies(self, job = False):
        # the repeated cycle at the position of every copy. For the views at most MAX_PREVIEW_COPIES, for the job
        # all of them in the order the machine runs them (job_order), positions rounded to 4 decimals like the pattern macros did, so the moves stay the same
        indices = self.job_order() if job else range(min(self.copy_count(), MAX_PREVIEW_COPIES))
        rounded = (lambda value: round(value, 4)) if job else (lambda value: value)
        result = []
        for index in indices:
            moved = copy.deepcopy(self.inner)
            for key_x, key_y in self.inner._points:
                x, y = self.move_point(self.inner.value(key_x), self.inner.value(key_y), index)
                moved.params[key_x][1], moved.params[key_y][1] = rounded(x), rounded(y)
            if "ROTATION" in moved.params:
                moved.params["ROTATION"][1] = rounded(self.move_rotation(self.inner.value("ROTATION"), index))
            result.append(moved)
        return result

    def job_order(self):
        return range(self.copy_count())

    def write_toolpath(self, path, tool):
        copies = self.copies(job=True)
        for number, moved in enumerate(copies, 1):
            path.comment(f"Copy {number} of {len(copies)}")
            moved.write_toolpath(path, tool)

    def makes_toolpath(self):
        return True

    def move_rotation(self, rotation, index):
        # orientation of a copy, only circle and mirror patterns turn the copies
        return rotation

    def turn(self, angle_deg):
        self.inner.turn(angle_deg)

    def size_handles(self):
        # those of the repeated cycle on the position below (it shares the parameter lists)
        return self.inner.size_handles()

    def cut_shape(self, tool_radius):
        shapes = [moved.cut_shape(tool_radius) for moved in self.copies()]
        return Union(shapes) if shapes else None

    def paint_icon(self, painter):
        self.inner.paint_icon(painter)

    def paint_inner_icon(self, painter, x, y, scale, mirrored = False, angle = 0):
        # the icon of the repeated cycle, smaller, its top left corner at x, y (the top right one if mirrored),
        # turned counterclockwise by angle (degrees) around its center
        painter.save()
        if angle:
            half = scale * cycleIcon.ICON_BOX / 2
            center = (x - half if mirrored else x + half), y + half
            painter.translate(*center)
            painter.rotate(-angle) # Qt turns clockwise on the screen (Y down)
            painter.translate(-center[0], -center[1])
        painter.translate(x, y)
        painter.scale(-scale if mirrored else scale, scale)
        self.inner.paint_icon(painter)
        painter.restore()

    def paint_xy(self, scene, tool_radius, highlight = False):
        for moved in self.copies():
            moved.paint_xy(scene, tool_radius, highlight)

    def paint_xz(self, scene, tool_radius, highlight = False):
        for moved in self.copies():
            moved.paint_xz(scene, tool_radius, highlight)


class CyclePatternGrid(PatternMixin, Cycle):
    name = tr("Grid Pattern")
    short_name = tr("Grid")
    code = "Pattern_Grid"
    _default_params = {
        "COUNT_X": [tr("Count in X"), 2],
        "COUNT_Y": [tr("Count in Y"), 1],
        "STEP_X": [tr("Spacing in X"), 20],
        "STEP_Y": [tr("Spacing in Y"), 20],
    }
    description = (tr('Repeats the cycle in a rectangular grid. **The position below is the first copy**, the others follow in '
                   'the positive direction of X and Y (negative spacing: the other way). Each copy runs the whole cycle.'))
    _hints = {
        'COUNT_X': tr('Count in X: number of copies in X, **at least 1**.'),
        'COUNT_Y': tr('Count in Y: number of copies in Y, **at least 1**.'),
        'STEP_X': tr('Spacing in X: distance from one copy to the next, measured between the same points of the copies. '
                  'Negative goes in the other direction.'),
        'STEP_Y': tr('Spacing in Y: distance from one copy to the next, measured between the same points of the copies. '
                  'Negative goes in the other direction.'),
    }

    def sketch_xy(self):
        # the current counts, at least 2 so that the spacing can be seen
        count_x, count_y = (min(max(count, 2), 4) for count in self.counts())
        step = 20
        elements = [sketch.stock_rect(-6, -6, (count_x - 1) * step + 6, (count_y - 1) * step + 6)]
        elements += [sketch.motif(col * step, row * step, ("COUNT_X",) * (row == 0) + ("COUNT_Y",) * (col == 0))
                    for row in range(count_y) for col in range(count_x)]
        return elements + [sketch.Point((0, 0), ()),
                           sketch.Dim((0, 0), (step, 0), ("STEP_X",), -9),
                           sketch.Dim((0, step), (0, 0), ("STEP_Y",), -9)]

    def rotatable(self):
        return False # the grid always runs along X and Y

    def counts(self):
        return max(int(self.value("COUNT_X")), 1), max(int(self.value("COUNT_Y")), 1)

    def job_order(self):
        # row by row, every second row backwards, so the tool doesn't travel back across the grid
        count_x, count_y = self.counts()
        return [row * count_x + (col if row % 2 == 0 else count_x - 1 - col)
                for row in range(count_y) for col in range(count_x)]

    def copy_count(self):
        count_x, count_y = self.counts()
        return count_x * count_y

    def move_point(self, x, y, index):
        row, col = divmod(index, self.counts()[0])
        return x + col * self.value("STEP_X"), y + row * self.value("STEP_Y")

    def pattern_errors(self):
        errors = []
        for axis in ("X", "Y"):
            count = int(self.value("COUNT_" + axis))
            if count < 1:
                errors.append(CycleError(tr("Count in {axis} ({count}) must be at least 1.").format(axis=axis, count=count),
                                         "COUNT_" + axis))
            if count > 1 and self.value("STEP_" + axis) == 0:
                errors.append(CycleError(tr("Spacing in {axis} must not be 0 with more than one copy.").format(axis=axis),
                                         "STEP_" + axis))
        return errors

    def paint_icon(self, painter):
        # four copies of the repeated cycle in rows and columns
        for x, y in ((0, 0), (8.5, 0), (0, 8.5), (8.5, 8.5)):
            self.paint_inner_icon(painter, x, y, 0.47)


class CyclePatternMirror(PatternMixin, Cycle):
    name = tr("Mirror Pattern")
    short_name = tr("Mirror")
    code = "Pattern_Mirror"
    extra_points = [("LINE_X", "LINE_Y")]
    _default_params = {
        "LINE_X": [tr("Line X"), 0],
        "LINE_Y": [tr("Line Y"), 0],
        "ANGLE": [tr("Line Angle"), 90],
    }
    description = (tr('Runs the cycle and then a copy mirrored across a line. **The position below is the original**, the line '
                   'is set by a point on it and its direction.'))
    _hints = {
        'LINE_X': tr('Line X: X position of a point on the mirror line.'),
        'LINE_Y': tr('Line Y: Y position of a point on the mirror line.'),
        'ANGLE': tr('Line Angle: direction of the mirror line in degrees. **90 is parallel to Y** (mirrors left and right), '
                 '**0 is parallel to X** (mirrors front and back).'),
    }

    def copy_count(self):
        return 2

    def sketch_xy(self):
        # the current angle of the line, the original on its right
        a = np.deg2rad(self.value("ANGLE"))
        along, normal = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        original, mirrored = 12 * along - 18 * normal, 12 * along + 18 * normal
        return [sketch.stock_rect(-30, -30, 30, 30),
                sketch.Line([tuple(-34 * along), tuple(34 * along)], "axis", ("ANGLE",)),
                sketch.Line([(0, 0), (22, 0)], "edge"),
                sketch.angle(0, 0, 14, 0, self.value("ANGLE"), ("ANGLE",)),
                sketch.motif(*original), sketch.Text(tuple(original + (0, 9)), "1"),
                sketch.motif(*mirrored), sketch.Text(tuple(mirrored + (0, 9)), "2"),
                sketch.Point((0, 0), ("LINE_X", "LINE_Y"))]

    def move_point(self, x, y, index):
        if index == 0:
            return x, y
        double = np.deg2rad(2 * self.value("ANGLE"))
        line_x = self.value("LINE_X")
        line_y = self.value("LINE_Y")
        dx = x - line_x
        dy = y - line_y
        return (float(line_x + dx * np.cos(double) + dy * np.sin(double)),
                float(line_y + dx * np.sin(double) - dy * np.cos(double)))

    def copies(self, job = False):
        # a mirror turns left into right: swapped ends put the material left of Start to End on the mirrored side
        result = super().copies(job)
        if ("X_END", "Y_END") in self.inner._points and not self.inner.mirror_keeps_direction:
            params = result[1].params
            for start, end in [("X_START", "X_END"), ("Y_START", "Y_END")] + list(self.inner.mirror_swapped_params):
                params[start][1], params[end][1] = params[end][1], params[start][1]
        return result

    def move_rotation(self, rotation, index):
        return rotation if index == 0 else 2 * self.value("ANGLE") - rotation

    def turn(self, angle_deg):
        super().turn(angle_deg)
        self.params["ANGLE"][1] += angle_deg # the direction of the line turns with its point

    def pattern_errors(self):
        return []

    def paint_icon(self, painter):
        # the repeated cycle and its mirror image on both sides of the axis
        self.paint_inner_icon(painter, 0, 4.25, 0.47)
        self.paint_inner_icon(painter, 16, 4.25, 0.47, mirrored = True)
        axis = cycleIcon.pen(cycleIcon.OUTLINE, 1)
        axis.setStyle(Qt.DashLine)
        axis.setCapStyle(Qt.FlatCap)
        painter.setPen(axis)
        painter.drawLine(QPointF(8, 0), QPointF(8, 16))


class CyclePatternCircle(PatternMixin, Cycle):
    name = tr("Circle Pattern")
    short_name = tr("Circle")
    code = "Pattern_Circle"
    extra_points = [("CENTER_X", "CENTER_Y")]
    _default_params = {
        "COUNT": [tr("Count"), 4],
        "CENTER_X": [tr("Center X"), 0],
        "CENTER_Y": [tr("Center Y"), 0],
        "SEGMENT": [tr("Segment Angle"), 360],
    }
    description = tr('Repeats the cycle around a center point, **the cycle turns with the pattern**. **The position below is the first copy**.')
    _hints = {
        'COUNT': tr('Count: number of copies **including the first one**, at least 1.'),
        'CENTER_X': tr('Center X: center of the circle the copies are spread around.'),
        'CENTER_Y': tr('Center Y: center of the circle the copies are spread around.'),
        'SEGMENT': tr('Segment Angle: part of the circle the copies are spread over, counterclockwise, negative is '
                   'clockwise. **360 spreads them evenly around the full circle.** Less puts the first and the last copy '
                   'at the two ends of the segment, e.g. 3 copies over 90 are at 0, 45 and 90 degrees.'),
    }

    def count(self):
        return max(int(self.value("COUNT")), 1)

    def sketch_xy(self):
        # the current count (2 to 8) and segment
        segment = self.value("SEGMENT")
        segment = min(max(segment, -360), 360) if segment else 360
        count = min(max(self.count(), 2), 8)
        divisions = count if abs(segment) >= 360 else count - 1
        r = 25
        copies = [(r * np.cos(np.deg2rad(i * segment / divisions)), r * np.sin(np.deg2rad(i * segment / divisions)))
                  for i in range(count)]
        return [sketch.stock_rect(-r - 9, -r - 9, r + 9, r + 9),
                sketch.Line(sketch.circle(0, 0, r), "axis"),
                sketch.Line([(0, 0), copies[0]], "edge"), # to the first copy
                sketch.angle(0, 0, r + 6, 0, segment, ("SEGMENT",)),
                *[sketch.motif(x, y, ("COUNT",)) for x, y in copies],
                sketch.Point((0, 0), ("CENTER_X", "CENTER_Y"))]

    def copy_count(self):
        return self.count()

    def copy_angle(self, index):
        segment = self.value("SEGMENT")
        divisions = self.count() if abs(segment) >= 360 else self.count() - 1
        return index * segment / max(divisions, 1)

    def move_rotation(self, rotation, index):
        return rotation + self.copy_angle(index)

    def move_point(self, x, y, index):
        angle = np.deg2rad(self.copy_angle(index))
        center_x = self.value("CENTER_X")
        center_y = self.value("CENTER_Y")
        dx = x - center_x
        dy = y - center_y
        return (float(center_x + dx * np.cos(angle) - dy * np.sin(angle)),
                float(center_y + dx * np.sin(angle) + dy * np.cos(angle)))

    def pattern_errors(self):
        errors = []
        count = int(self.value("COUNT"))
        segment = self.value("SEGMENT")
        if count < 1:
            errors.append(CycleError(tr("Count ({count}) must be at least 1.").format(count=count), "COUNT"))
        if count > 1 and segment == 0:
            errors.append(CycleError(tr("Segment Angle must not be 0 with more than one copy."), "SEGMENT"))
        if abs(segment) > 360:
            errors.append(CycleError(tr("Segment Angle ({angle}) must not be more than 360 degrees.").format(angle=f"{segment:g}"),
                                     "SEGMENT"))
        return errors

    def paint_icon(self, painter):
        # three copies of the repeated cycle on a circle, each turned with the pattern (the top one as it is)
        c = cycleIcon.CENTER
        painter.setPen(cycleIcon.pen(cycleIcon.OUTLINE, 0.8))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(c, c), 5, 5)
        size = 0.4 * cycleIcon.ICON_BOX
        for angle in (90, 210, 330):
            x = c + 5 * np.cos(np.deg2rad(angle)) - size / 2
            y = c - 5 * np.sin(np.deg2rad(angle)) - size / 2
            self.paint_inner_icon(painter, x, y, 0.4, angle = angle - 90)
