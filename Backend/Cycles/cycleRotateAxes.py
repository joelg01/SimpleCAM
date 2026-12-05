import numpy as np
from PySide6.QtGui import QColor

from Backend import cycleIcon, sketch
from Backend.cycle import Cycle
from Backend.rotaryFrame import Frame, IDENTITY


class CycleRotateAxes(Cycle):
    """
    Turns the rotary axes with the Klipper macro Rotate_Axes (Macros/CNC_Mill/Rotary.cfg). The following cycles are
    shown on the part in that position. It removes no material itself.
    """
    name = "Rotate Axes"
    code = "Rotate_Axes"
    color = (190, 120, 255) # purple like the cycles milled turned in the 2D views
    ANGLES = ("A", "B", "C")
    POINT_HINT = ('A point of the part in the original work coordinates. **It becomes X0 Y0 Z0 of the '
                  'following cycles**, so put it on the face to mill: Z0 is then that surface.')
    _default_params = {
        "A": ["A Angle", 0.0],
        "B": ["B Angle", 0.0],
        "C": ["C Angle", 0.0],
        "X": ["Rotation Point X", 0.0],
        "Y": ["Rotation Point Y", 0.0],
        "Z": ["Rotation Point Z", 0.0],
    }
    _points = [("X", "Y")]
    other = True
    description = ('Retracts, turns the rotary axes and stops, the following cycles are programmed for the part in that '
                   'position. **Only B turns the program axes**, so Z always runs along the tool. A and C keep X, Y and Z '
                   'parallel to the machine and move the rotation point with the table.')
    _hints = {
        'A': 'A Angle: table around X, **absolute** in degrees. Positive moves the +Y side of the table down.',
        'B': 'B Angle: head around Y, **absolute** in degrees. The program axes turn with the head.',
        'C': 'C Angle: table around Z, **absolute** in degrees. Positive turns the table clockwise seen from above.',
        'X': POINT_HINT,
        'Y': POINT_HINT,
        'Z': POINT_HINT,
    }

    def sketch_xy(self):
        # oblique view of the axes, each arc turns positive (right hand rule)
        def point(x, y, z):
            return x + 0.5 * y, 0.4 * y + z

        def turn(center, u, v, keys):
            # arc around the axis u x v
            angles = np.deg2rad(np.linspace(-40, 250, 24))
            return sketch.Line([point(*(np.array(center) + 8 * np.cos(a) * np.array(u) + 8 * np.sin(a) * np.array(v)))
                                for a in angles], "edge", keys, True)

        return [sketch.Line([point(0, 0, 0), point(44, 0, 0)], "axis"), sketch.Text(point(49, 0, 0), "X"),
                sketch.Line([point(0, 0, 0), point(0, 44, 0)], "axis"), sketch.Text(point(0, 49, 0), "Y"),
                sketch.Line([point(0, 0, 0), point(0, 0, 44)], "axis"), sketch.Text(point(0, 0, 49), "Z"),
                turn((32, 0, 0), (0, 1, 0), (0, 0, 1), ("A",)),
                turn((0, 24, 0), (0, 0, 1), (1, 0, 0), ("B",)),
                turn((0, 0, 32), (1, 0, 0), (0, 1, 0), ("C",)),
                sketch.Point(point(0, 0, 0), ("X", "Y", "Z"))]

    def __init__(self, gcode = ""):
        super().__init__(gcode)
        self.update_name()

    def read_gcode(self, gcode):
        super().read_gcode(gcode)
        # the macro keeps the value of an angle that isn't in the line, saving must not turn that into 0
        written = {part.split("=", 1)[0] for part in gcode.split()[1:]}
        for key in self.ANGLES:
            if key not in written:
                del self.params[key]

    def update_parameter(self, key, value):
        super().update_parameter(key, value)
        self.update_name()

    def update_name(self):
        # shows the angles in the program list, e.g. "Rotate Axes: A0 B90 C0"
        angles = " ".join(f"{key}{self.params[key][1]:g}" for key in self.ANGLES if key in self.params)
        self.name = f"{CycleRotateAxes.name}: {angles}"

    def rotatable(self):
        return False # turning the program in XY doesn't turn the angles of the machine with it

    def frame_after(self, frame):
        a, b, c = (self.value(key) if key in self.params else previous
                   for key, previous in zip(self.ANGLES, (frame.a, frame.b, frame.c)))
        return Frame(a, b, c, self.value("X"), self.value("Y"), self.value("Z"))

    def handle_frame(self, frame):
        return IDENTITY # the rotation point is a point of the part in the original coordinates

    def paint_icon(self, painter):
        cycleIcon.turn_arrow(painter, QColor(*self.color).darker(115))
