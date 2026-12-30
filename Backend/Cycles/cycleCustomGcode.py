from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QFont, Qt

from Backend import cycleIcon
from Backend.cycle import Cycle
from Backend.i18n import tr


class CycleCustomGcode(Cycle):
    """
    One line of free G-code (e.g. G4 P1000 or a macro without its own cycle class).
    Cycle.from_data() also uses it for an entry of a program file that no cycle class can read.
    It is not visualized, shifted or rotated.
    """
    name = tr("Custom Gcode")
    code = "Custom_Gcode"
    color = (30, 45, 60) # dark, not visualized
    other = True
    _default_params = {
        "GCODE": [tr("G-Code"), ""]
    }
    description = tr('One line of free G-code, **sent to the machine unchanged**, e.g. G4 P1000 to wait or PAUSE to stop until RESUME. **Not shown in the visualization** and not moved by shift or rotate.')
    _hints = {
        'GCODE': tr('G-Code: the command line exactly as Klipper should receive it, e.g. G4 P1000 or a macro call with parameters.'),
    }

    def __init__(self, gcode = ""):
        super().__init__()
        self.update_parameter("GCODE", gcode)

    def read_gcode(self, gcode):
        return # the whole line is the parameter, see __init__

    def create_gcode(self):
        return self.params["GCODE"][1]

    def set_values(self, values):
        self.update_parameter("GCODE", values.get("GCODE", ""))

    def update_parameter(self, key, value):
        self.params[key][1] = str(value).strip()
        parts = self.params["GCODE"][1].split()
        # show the command in the program list, e.g. "Custom: M6"
        self.name = tr("Custom: {command}").format(command=parts[0]) if parts else CycleCustomGcode.name

    def summary(self):
        # the whole line, the name only has its command
        line = self.params["GCODE"][1]
        return line if len(line.split()) > 1 else ""

    def paint_icon(self, painter):
        # a "G" for a free G-code line
        font = QFont()
        font.setPixelSize(14)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(*self.color))
        painter.drawText(QRectF(0, 0, cycleIcon.ICON_BOX, cycleIcon.ICON_BOX), Qt.AlignCenter, "G")
