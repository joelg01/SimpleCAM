import copy

import numpy as np
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, Qt

from Backend import cycleIcon, sketch
from Backend.cycle import Cycle, CycleError
from Backend.rotaryFrame import IDENTITY
from Backend.i18n import tr


class PatternMixin:
    """
    Repeats the cycles in it: those after it in the program with a higher level (Cycle.level), which can be patterns too.
    The pattern itself has only its own parameters and no moves, each cycle in it writes its moves once per copy
    (Cycle.copies). So all copies of one cycle are milled before the next one, and a tool change between them runs once.
    Only a mixin: Cycle.__subclasses__() finds only direct subclasses, and each pattern has to be one.
    """
    pattern = True
    color = (70, 120, 190) # blue, only for its icon

    @staticmethod
    def inner_classes():
        # the cycles the menu offers for a new pattern: those that mill
        return [cycle for cycle in Cycle.__subclasses__() if not (cycle.other or cycle.pinned or cycle.pattern)]

    def job_order(self):
        return range(self.copy_count())

    def summary(self):
        try:
            count = self.count() if self.turns else self.copy_count()
        except (KeyError, TypeError, ValueError):
            return ""
        return f"{count}× {super().summary()}".strip()

    def place(self, cycle, index):
        # copy number index of a cycle in the pattern, 0 is the cycle itself
        moved = copy.deepcopy(cycle)
        if index > 0:
            moved.transform(lambda x, y: self.move_point(x, y, index), lambda angle: self.move_rotation(angle, index),
                            self.mirrored)
        return moved

    mirrored = False # the copies are mirror images

    def move_rotation(self, rotation, index):
        # orientation of a copy, only circle and mirror patterns turn the copies
        return rotation

    def errors(self, tool):
        return self.pattern_errors()

    def paint_copy(self, painter, x, y, size, angle = 0):
        # one copy in the icon, a square around x, y turned counterclockwise by angle (degrees)
        painter.save()
        painter.translate(x, y)
        painter.rotate(-angle) # Qt turns clockwise on the screen (Y down)
        cycleIcon.area(painter, self.color, cycleIcon.OUTLINE)
        painter.drawRect(QRectF(-size / 2, -size / 2, size, size))
        painter.restore()


class CyclePatternGrid(PatternMixin, Cycle):
    name = tr("Grid Pattern")
    code = "Pattern_Grid"
    _default_params = {
        "COUNT_X": [tr("Count in X"), 2],
        "COUNT_Y": [tr("Count in Y"), 1],
        "STEP_X": [tr("Spacing in X"), 20],
        "STEP_Y": [tr("Spacing in Y"), 20],
    }
    description = (tr('Repeats the cycles in it (indented below it in the list) in a rectangular grid. **They are the first copy**, '
                   'the others follow in the positive direction of X and Y (negative spacing: the other way). **Each cycle '
                   'mills all its copies before the next one starts.**'))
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
        for x, y in ((3.5, 3.5), (12.5, 3.5), (3.5, 12.5), (12.5, 12.5)):
            self.paint_copy(painter, x, y, 5)


class CyclePatternMirror(PatternMixin, Cycle):
    name = tr("Mirror Pattern")
    code = "Pattern_Mirror"
    _points = [("LINE_X", "LINE_Y")]
    _default_params = {
        "LINE_X": [tr("Line X"), 0],
        "LINE_Y": [tr("Line Y"), 0],
        "ANGLE": [tr("Line Angle"), 90],
    }
    description = (tr('Repeats the cycles in it (indented below it in the list) mirrored across a line, set by a point on it and '
                   'its direction. **They are the original.** Each cycle mills the original and its copy before the next one '
                   'starts.'))
    _hints = {
        'LINE_X': tr('Line X: X position of a point on the mirror line.'),
        'LINE_Y': tr('Line Y: Y position of a point on the mirror line.'),
        'ANGLE': tr('Line Angle: direction of the mirror line in degrees. **90 is parallel to Y** (mirrors left and right), '
                 '**0 is parallel to X** (mirrors front and back).'),
    }

    mirrored = True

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

    def move_rotation(self, rotation, index):
        return rotation if index == 0 else 2 * self.value("ANGLE") - rotation

    def turn(self, angle_deg):
        self.params["ANGLE"][1] += angle_deg # the direction of the line turns with its point

    def pattern_errors(self):
        return []

    def paint_icon(self, painter):
        # a copy on both sides of the axis
        c = cycleIcon.CENTER
        for side in (-1, 1):
            cycleIcon.area(painter, self.color, cycleIcon.OUTLINE)
            painter.drawPolygon(cycleIcon.polygon([(c + side * 2, 13), (c + side * 2, 3), (c + side * 7, 13)]))
        axis = cycleIcon.pen(cycleIcon.OUTLINE, 1)
        axis.setStyle(Qt.DashLine)
        axis.setCapStyle(Qt.FlatCap)
        painter.setPen(axis)
        painter.drawLine(QPointF(c, 0), QPointF(c, 16))


class SegmentMixin(PatternMixin):
    """A number of copies (COUNT) spread over an angle (SEGMENT)"""
    def count(self):
        return max(int(self.value("COUNT")), 1)

    def copy_count(self):
        return self.count()

    def copy_angle(self, index):
        segment = self.value("SEGMENT")
        divisions = self.count() if abs(segment) >= 360 else self.count() - 1
        return index * segment / max(divisions, 1)

    def shown_angles(self):
        # for the picture: the current segment, and the angles of the current count (2 to 8) of copies
        segment = self.value("SEGMENT")
        segment = min(max(segment, -360), 360) if segment else 360
        count = min(max(self.count(), 2), 8)
        divisions = count if abs(segment) >= 360 else count - 1
        return segment, [i * segment / divisions for i in range(count)]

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


class CyclePatternCircle(SegmentMixin, Cycle):
    name = tr("Circle Pattern")
    code = "Pattern_Circle"
    _points = [("CENTER_X", "CENTER_Y")]
    _default_params = {
        "COUNT": [tr("Count"), 4],
        "CENTER_X": [tr("Center X"), 0],
        "CENTER_Y": [tr("Center Y"), 0],
        "SEGMENT": [tr("Segment Angle"), 360],
    }
    description = (tr('Repeats the cycles in it (indented below it in the list) around a center point, **they turn with the '
                      'pattern**. **They are the first copy.** Each cycle mills all its copies before the next one starts.'))
    _hints = {
        'COUNT': tr('Count: number of copies **including the first one**, at least 1.'),
        'CENTER_X': tr('Center X: center of the circle the copies are spread around.'),
        'CENTER_Y': tr('Center Y: center of the circle the copies are spread around.'),
        'SEGMENT': tr('Segment Angle: part of the circle the copies are spread over, counterclockwise, negative is '
                   'clockwise. **360 spreads them evenly around the full circle.** Less puts the first and the last copy '
                   'at the two ends of the segment, e.g. 3 copies over 90 are at 0, 45 and 90 degrees.'),
    }

    def sketch_xy(self):
        segment, angles = self.shown_angles()
        r = 25
        copies = [(r * np.cos(a), r * np.sin(a)) for a in np.deg2rad(angles)]
        return [sketch.stock_rect(-r - 9, -r - 9, r + 9, r + 9),
                sketch.Line(sketch.circle(0, 0, r), "axis"),
                sketch.Line([(0, 0), copies[0]], "edge"), # to the first copy
                sketch.angle(0, 0, r + 6, 0, segment, ("SEGMENT",)),
                *[sketch.motif(x, y, ("COUNT",)) for x, y in copies],
                sketch.Point((0, 0), ("CENTER_X", "CENTER_Y"))]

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

    def paint_icon(self, painter):
        # copies on a circle, turned with the pattern
        c = cycleIcon.CENTER
        painter.setPen(cycleIcon.pen(cycleIcon.OUTLINE, 0.8))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(c, c), 5, 5)
        for angle in (90, 210, 330):
            self.paint_copy(painter, c + 5 * np.cos(np.deg2rad(angle)), c - 5 * np.sin(np.deg2rad(angle)), 4.5, angle)


class CyclePatternRotary(SegmentMixin, Cycle):
    """
    Repeats its cycles around a rotary axis of the table: the job turns the axis between the copies and runs all cycles
    in it before it turns on (Program.steps), unlike the other patterns. At the end it turns back.
    """
    name = tr("Rotary Pattern")
    code = "Pattern_Rotary"
    color = (190, 120, 255) # purple like the cycles milled turned in the 2D views
    turns = True
    MAX_COUNT = 100 # every copy turns the machine and is calculated on its own
    _points = [("CENTER_X", "CENTER_Y")]
    _default_params = {
        "AXIS": [tr("Rotary Axis"), "C"],
        "COUNT": [tr("Count"), 4],
        "SEGMENT": [tr("Segment Angle"), 360],
        "CENTER_X": [tr("Center X"), 0],
        "CENTER_Y": [tr("Center Y"), 0],
        "CENTER_Z": [tr("Center Z"), 0],
    }
    choice_params = {"AXIS": [(tr("A (around X)"), "A"), (tr("C (around Z)"), "C")]}
    description = (tr('Repeats the cycles in it (indented below it in the list) on several sides of the part: **it turns the '
                      'rotary axis for each copy and runs all cycles in it there** before it turns on, tool changes too. '
                      '**They are the first copy**, in the position the part has before the pattern. At the end the axis '
                      'turns back.'))
    CENTER_HINT = tr('A point on the line the copies turn around, usually the middle of the part, **in the original work '
                     'coordinates** (all axes at 0). C only uses X and Y of it, A only Y and Z.')
    _hints = {
        'AXIS': tr('Rotary Axis: the table axis that turns between the copies. **C turns around Z of the part, A around X** '
                   '(with C turned before, around the direction the table then has along X).'),
        'COUNT': tr('Count: number of copies **including the first one**, 1 to {maximum}.').format(maximum=MAX_COUNT),
        'SEGMENT': tr('Segment Angle: part of the turn the copies are spread over, the angle of the axis increases from '
                      'copy to copy, negative decreases it. **360 spreads them evenly over the full turn**, 4 copies are 90 '
                      'degrees apart. Less puts the first and the last copy at the two ends of the segment, e.g. 3 '
                      'copies over 90 are at 0, 45 and 90 degrees. **The axis has to reach these angles.**'),
        'CENTER_X': CENTER_HINT,
        'CENTER_Y': CENTER_HINT,
        'CENTER_Z': CENTER_HINT,
    }

    def axis(self):
        return str(self.params["AXIS"][1])

    def turned_frames(self, frame):
        # the frame of every copy, frame is the position before the pattern and that of the first one
        if self.pattern_errors():
            return [frame]
        center = [self.value(key) for key in ("CENTER_X", "CENTER_Y", "CENTER_Z")]
        return [frame] + [frame.turned_by(self.axis(), self.copy_angle(i), center) for i in range(1, self.count())]

    def pattern_errors(self):
        errors = super().pattern_errors()
        if self.count() > self.MAX_COUNT:
            errors.append(CycleError(tr("Count ({count}) must be at most {maximum}.").format(
                count=self.count(), maximum=self.MAX_COUNT), "COUNT"))
        if self.axis() not in ("A", "C"):
            errors.append(CycleError(tr("The rotary axis must be A or C."), "AXIS"))
        return errors

    def rotatable(self):
        return False # the direction of the axis is given by the machine

    def shift(self, shift_x, shift_y, shift_z):
        super().shift(shift_x, shift_y, shift_z)
        self.params["CENTER_Z"][1] += shift_z

    def handle_frame(self, frame):
        return IDENTITY # the center is a point of the part in the original coordinates

    def handle_height(self):
        return self.value("CENTER_Z")

    def sketch_xy(self):
        # the part seen along the axis, from its positive end
        segment, angles = self.shown_angles()
        r = 25
        right, up = ("Y", "Z") if self.axis() == "A" else ("X", "Y")
        return [sketch.Area(sketch.circle(0, 0, r), "stock"),
                *[sketch.motif((r - 4) * np.cos(a), (r - 4) * np.sin(a), ("COUNT",)) for a in np.deg2rad(angles)],
                sketch.angle(0, 0, r + 6, 0, segment, ("SEGMENT",)),
                sketch.Line([(0, 0), (14, 0)], "edge", ("AXIS",), True), sketch.Text((10, -5), right),
                sketch.Line([(0, 0), (0, 14)], "edge", ("AXIS",), True), sketch.Text((-5, 10), up),
                sketch.Point((0, 0), ("CENTER_X", "CENTER_Y", "CENTER_Z"))]

    def paint_icon(self, painter):
        # a copy with a turning arrow around it
        cycleIcon.turn_arrow(painter, QColor(*self.color).darker(115))
        self.paint_copy(painter, cycleIcon.CENTER, cycleIcon.CENTER, 4.5)
