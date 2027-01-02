import numpy as np

from Backend.contours import ContourSelection
from Backend.Cycles.cycleDxfDrawing import CycleDxfDrawing
from Backend.Cycles.cycleResetRotation import CycleResetRotation
from Backend.Cycles.cycleRotateAxes import CycleRotateAxes
from Backend.i18n import tr
from Backend.machineModel import on_increment
from Backend.profilePath import PathError
from Backend.rotaryFrame import Frame, rotation_x, rotation_y, rotation_z
from Backend.stock import Stock


# Chooses contours on a side of an imported part: as it is seen along the tool after turning the rotary axes. The cycles
# made from them come after a Rotate Axes.

SAME_ANGLE = 1e-3 # degrees


def clean(degrees):
    # above -180 to 180, without -0
    angle = round(float(degrees + 180) % 360 - 180, 4) + 0.0
    return 180.0 if angle == -180 else angle


def ways(angle, limits):
    # the same angle a turn further or back that lies in the travel of the axis, the shortest first
    low, high = limits
    return sorted((angle + turn for turn in (-360, 0, 360) if low <= angle + turn <= high),
                  key=lambda way: (abs(way), -way))


def turned_to(normal, axes, limits, increments = None):
    """
    The angles (a, b, c) that turn a surface to the tool, normal: its direction on the part, out of the material. axes: the
    rotary axes the machine has, limits: their travel, increments: of the angles they can stop at, 0 for any. Raises
    PathError if it can't.
    """
    x, y, z = np.asarray(normal, dtype=float) / np.linalg.norm(normal)
    tilt = np.rad2deg(np.arccos(np.clip(z, -1, 1)))
    flat = np.hypot(x, y) < 1e-7 # straight down: any C
    table = 0.0 if flat else np.rad2deg(np.arctan2(x, -y))
    head = 0.0 if flat else np.rad2deg(np.arctan2(y, x))
    roll, swing = np.rad2deg(np.arctan2(-y, z)) if np.hypot(y, z) > 1e-7 else 0.0, np.rad2deg(np.arcsin(np.clip(x, -1, 1)))
    # with A and C, B and C, A and B, each two ways. One axis alone is one of them with the other angle 0
    found = [(tilt, 0, table), (-tilt, 0, table + 180), (0, tilt, head), (0, -tilt, head + 180),
             (roll, swing, 0), (roll + 180, 180 - swing, 0)]
    if flat:
        found += [(-tilt, 0, 0), (0, -tilt, 0)]
    found = [tuple(clean(angle) for angle in angles) for angles in found]
    found = [angles for angles in found if all(angle == 0 or axis in axes for axis, angle in zip("ABC", angles))]

    def reachable(increments):
        possible = []
        for angles in found:
            reached = []
            for axis, angle in zip("ABC", angles):
                turns = [angle] if angle == 0 or limits is None else ways(angle, limits[axis])
                reached.append([turn for turn in turns if on_increment(turn, increments.get(axis, 0))])
            if all(reached): # e.g. a table that goes from 0 to 360
                possible.append(tuple(way[0] for way in reached))
        # the table before the head, which also turns the program axes, then as few and short turns as possible
        return sorted(possible, key=lambda angles: (angles[1] != 0, sum(angle != 0 for angle in angles), sum(map(abs, angles))))

    increments = increments or {}
    possible = reachable(increments)
    if possible:
        return possible[0]
    between = reachable({}) # where the axes would have to stop between their increments
    if not between:
        raise PathError(tr("The rotary axes of the machine can't turn this side to the tool."))
    axis, angle = next((axis, angle) for axis, angle in zip("ABC", between[0]) if not on_increment(angle, increments.get(axis, 0)))
    raise PathError(tr("The machine can't turn this side to the tool: {axis} would have to stop at {angle}°, but it only stops "
                       "every {increment}° (machine model).").format(axis=axis, angle=f"{angle:g}", increment=f"{increments[axis]:g}"))


def euler(matrix):
    # angles around X, then Y, then Z (fixed axes) of a rotation matrix
    y = np.arcsin(np.clip(-matrix[2, 0], -1, 1))
    if abs(matrix[2, 0]) > 1 - 1e-10: # X and Z turn around the same axis
        x, z = 0.0, np.arctan2(-matrix[0, 1], matrix[1, 1])
    else:
        x, z = np.arctan2(matrix[2, 1], matrix[2, 2]), np.arctan2(matrix[1, 0], matrix[0, 0])
    return [round(float(np.rad2deg(angle)), 6) + 0.0 for angle in (x, y, z)]


def import_in(source, source_frame, frame):
    # the same part as the import source, as an import in the program coordinates of another frame
    part, scale = source.drawing.part, source.value("SCALE")
    angle_x, angle_y = source.part_turns()
    turn = rotation_z(source.value("ROTATION")) @ rotation_y(angle_y) @ rotation_x(angle_x)
    offset = np.array([*source.placement()[1], source.value("Z") - scale * part.drawing(angle_x, angle_y).top])
    to_frame = frame.rotation.T @ source_frame.rotation
    angle_x, angle_y, angle_z = euler(to_frame @ turn)
    offset = to_frame @ offset + frame.rotation.T @ (source_frame.point - frame.point)
    drawing = part.drawing(angle_x, angle_y)
    cycle = CycleDxfDrawing()
    cycle.set_drawing(drawing, source.file_name)
    for key, value in {"X": offset[0], "Y": offset[1], "Z": offset[2] + scale * drawing.top, "SCALE": scale,
                       "ROTATION_X": angle_x, "ROTATION_Y": angle_y, "ROTATION": angle_z}.items():
        cycle.params[key][1] = float(value)
    return cycle


class SideSelection(ContourSelection):
    """
    The elements chosen on a side of an import. cycle is the part as it lies in frame, the rotary position for that side.
    rotation: the Rotate Axes cycle of the program that turns to it, None if it has to be made.
    """
    def __init__(self, source, source_frame, angles, rotation = None, frame = None):
        self.source = source
        self.angles = angles
        self.rotation = rotation
        if rotation is None:
            # the zero on the outermost surface of this side, at its lower left corner
            frame = Frame(*angles)
            part = import_in(source, source_frame, frame)
            points = part.solid()[0].reshape(-1, 3)
            corner = np.array([points[:, 0].min(), points[:, 1].min(), part.value("Z")])
            frame = Frame(*angles, *(np.round(frame.rotation @ corner, 5) + 0.0))
        super().__init__(import_in(source, source_frame, frame))
        self.frame = frame
        self.context = None # what of the program it was made for, see MainPageHandler.side

    def fits(self, cycle):
        return cycle is self.source

    def same_side(self, other):
        return isinstance(other, SideSelection) and other.source is self.source and other.angles == self.angles

    def stock(self, stock):
        # (the raw material in the coordinates of this side, None if it lies askew, its top there) of the defined Stock
        if stock is None:
            return None, None
        low, high = stock.low(), stock.high()
        corners = np.array([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])
        corners = self.frame.to_program(corners)
        low, high = corners.min(axis=0), corners.max(axis=0)
        square = np.all(np.isclose(np.abs(self.frame.rotation), 0, atol=1e-6) | np.isclose(np.abs(self.frame.rotation), 1, atol=1e-6))
        block = Stock(low[0], low[1], high[0] - low[0], high[1] - low[1], high[2], low[2]) if square else None
        return block, float(high[2])

    def rotate_cycle(self):
        return rotate_cycle(self.frame)


def rotate_cycle(frame):
    # the cycle that turns to a frame
    if not frame.turned():
        return CycleResetRotation()
    cycle = CycleRotateAxes()
    for key, value in zip(("A", "B", "C", "X", "Y", "Z"), (frame.a, frame.b, frame.c, *frame.point)):
        cycle.update_parameter(key, float(value))
    return cycle


def find_rotation(program, frames, row, angles):
    # the row of a Rotate Axes to these angles below an import, None without one
    for index in range(row + 1, len(frames)):
        cycle = program.program_array[index]
        if cycle.reference or cycle.starts_operation:
            break # its cycles belong to another drawing
        if cycle.enabled and cycle.level == 0 and isinstance(cycle, CycleRotateAxes):
            frame = frames[index]
            if all(abs(a - b) < SAME_ANGLE for a, b in zip(angles, (frame.a, frame.b, frame.c))):
                return index
    return None
