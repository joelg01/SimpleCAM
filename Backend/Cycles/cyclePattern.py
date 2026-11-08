import copy

import numpy as np

from Backend.cutShapes import Union
from Backend.cycle import Cycle, CycleError


MAX_PREVIEW_COPIES = 400 # a typed count like 9999 must not freeze the views, the machine still gets the full count


class PatternMixin:
    """
    Repeats one cycle with a pattern macro (Macros/CNC_Mill/Pattern.cfg), which does the actual work on the machine.
    The parameters of the repeated cycle share the list of the pattern, so they are edited and saved in one line.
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

    def read_gcode(self, gcode):
        parts = gcode.split()
        names = [part.split("=", 1)[1].upper() for part in parts if part.upper().startswith("CYCLE=")]
        self.set_inner(next((inner for inner in self.inner_classes()
                             if inner.code.upper() in names or (inner.legacy_code or "").upper() in names), None))
        super().read_gcode(" ".join(part for part in parts if not part.upper().startswith("CYCLE=")))

    def create_gcode(self):
        return " ".join([self.code, f"CYCLE={self.inner.code}"] + [f"{key}={value[1]}" for key, value in self.params.items()])

    def hint(self, key):
        return self._hints.get(key) or self.inner.hint(key)

    def errors(self, tool):
        return self.pattern_errors() + self.inner.errors(tool)

    def copies(self):
        # the repeated cycle at the position of every copy, the math of the macro
        result = []
        for index in range(min(self.copy_count(), MAX_PREVIEW_COPIES)):
            moved = copy.deepcopy(self.inner)
            for key_x, key_y in self.inner._points:
                moved.params[key_x][1], moved.params[key_y][1] = self.move_point(self.inner.value(key_x), self.inner.value(key_y), index)
            if "ROTATION" in moved.params:
                moved.params["ROTATION"][1] = self.move_rotation(self.inner.value("ROTATION"), index)
            result.append(moved)
        return result

    def move_rotation(self, rotation, index):
        # orientation of a copy, only circle and mirror patterns turn the copies
        return rotation

    def turn(self, angle_deg):
        self.inner.turn(angle_deg)

    def cut_shape(self, tool_radius):
        shapes = [moved.cut_shape(tool_radius) for moved in self.copies()]
        return Union(shapes) if shapes else None

    def paint_xy(self, scene, tool_radius, highlight = False):
        for moved in self.copies():
            moved.paint_xy(scene, tool_radius, highlight)

    def paint_xz(self, scene, tool_radius, highlight = False):
        for moved in self.copies():
            moved.paint_xz(scene, tool_radius, highlight)


class CyclePatternGrid(PatternMixin, Cycle):
    name = "Grid Pattern"
    short_name = "Grid"
    code = "Pattern_Grid"
    _default_params = {
        "COUNT_X": ["Count in X", 2],
        "COUNT_Y": ["Count in Y", 1],
        "STEP_X": ["Spacing in X", 20],
        "STEP_Y": ["Spacing in Y", 20],
    }
    description = ('Repeats the cycle in a rectangular grid. The position below is the first copy, the others follow in '
                   'the positive direction of X and Y (negative spacing: the other way). Each copy runs the whole cycle.')
    _hints = {
        'COUNT_X': 'Count in X: number of copies in X, at least 1.',
        'COUNT_Y': 'Count in Y: number of copies in Y, at least 1.',
        'STEP_X': 'Spacing in X: distance from one copy to the next, measured between the same points of the copies. '
                  'Negative goes in the other direction.',
        'STEP_Y': 'Spacing in Y: distance from one copy to the next, measured between the same points of the copies. '
                  'Negative goes in the other direction.',
    }

    def rotatable(self):
        return False # the macro's grid always runs along X and Y

    def counts(self):
        return max(int(self.value("COUNT_X")), 1), max(int(self.value("COUNT_Y")), 1)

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
                errors.append(CycleError(f"Count in {axis} ({count}) must be at least 1.", "COUNT_" + axis))
            if count > 1 and self.value("STEP_" + axis) == 0:
                errors.append(CycleError(f"Spacing in {axis} must not be 0 with more than one copy.", "STEP_" + axis))
        return errors


class CyclePatternMirror(PatternMixin, Cycle):
    name = "Mirror Pattern"
    short_name = "Mirror"
    code = "Pattern_Mirror"
    extra_points = [("LINE_X", "LINE_Y")]
    _default_params = {
        "LINE_X": ["Line X", 0],
        "LINE_Y": ["Line Y", 0],
        "ANGLE": ["Line Angle", 90],
    }
    description = ('Runs the cycle and then a copy mirrored across a line. The position below is the original, the line '
                   'is set by a point on it and its direction.')
    _hints = {
        'LINE_X': 'Line X: X position of a point on the mirror line.',
        'LINE_Y': 'Line Y: Y position of a point on the mirror line.',
        'ANGLE': 'Line Angle: direction of the mirror line in degrees. 90 is parallel to Y (mirrors left and right), '
                 '0 is parallel to X (mirrors front and back).',
    }

    def copy_count(self):
        return 2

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

    def copies(self):
        # a mirror turns left into right: swapped ends put the material left of Start to End on the mirrored side
        result = super().copies()
        if ("X_END", "Y_END") in self.inner._points and not self.inner.mirror_keeps_direction:
            params = result[1].params
            for start, end in (("X_START", "X_END"), ("Y_START", "Y_END")):
                params[start][1], params[end][1] = params[end][1], params[start][1]
        return result

    def move_rotation(self, rotation, index):
        return rotation if index == 0 else 2 * self.value("ANGLE") - rotation

    def turn(self, angle_deg):
        super().turn(angle_deg)
        self.params["ANGLE"][1] += angle_deg # the direction of the line turns with its point

    def pattern_errors(self):
        return []


class CyclePatternCircle(PatternMixin, Cycle):
    name = "Circle Pattern"
    short_name = "Circle"
    code = "Pattern_Circle"
    extra_points = [("CENTER_X", "CENTER_Y")]
    _default_params = {
        "COUNT": ["Count", 4],
        "CENTER_X": ["Center X", 0],
        "CENTER_Y": ["Center Y", 0],
        "SEGMENT": ["Segment Angle", 360],
    }
    description = 'Repeats the cycle around a center point, the cycle turns with the pattern. The position below is the first copy.'
    _hints = {
        'COUNT': 'Count: number of copies including the first one, at least 1.',
        'CENTER_X': 'Center X: center of the circle the copies are spread around.',
        'CENTER_Y': 'Center Y: center of the circle the copies are spread around.',
        'SEGMENT': 'Segment Angle: part of the circle the copies are spread over, counterclockwise, negative is '
                   'clockwise. 360 spreads them evenly around the full circle. Less puts the first and the last copy '
                   'at the two ends of the segment, e.g. 3 copies over 90 are at 0, 45 and 90 degrees.',
    }

    def count(self):
        return max(int(self.value("COUNT")), 1)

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
            errors.append(CycleError(f"Count ({count}) must be at least 1.", "COUNT"))
        if count > 1 and segment == 0:
            errors.append(CycleError("Segment Angle must not be 0 with more than one copy.", "SEGMENT"))
        if abs(segment) > 360:
            errors.append(CycleError(f"Segment Angle ({segment:g}) must not be more than 360 degrees.", "SEGMENT"))
        return errors
