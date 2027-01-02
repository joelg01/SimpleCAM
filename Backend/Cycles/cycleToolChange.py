from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor

from Backend import cycleIcon
from Backend.cycle import Cycle
from Backend.i18n import tr


class CycleToolChange(Cycle):
    """
    Tool change with the Klipper macro M6 (Macros/CNC_Mill/Tool.cfg). It selects a tool of the
    tool table on the machine, waits for the change and applies its length offset. Not visualized, shifted or rotated.
    """
    name = tr("Tool Change")
    code = "M6"
    color = (140, 143, 148) # gray like the shank on the tools page
    _default_params = {
        "T": [tr("Tool"), 1]
    }
    tool_params = ["T"]
    other = True
    description = (tr('Selects a tool with M6 T<n>: the following cycles use its diameter and cutting data, and its length '
                   'is applied as Z offset. **The job for the machine first defines the tool with its cutting data for '
                   'the material of the Stock entry** (a Tool line), so the machine doesn\'t need it stored.'))
    _hints = {
        'T': tr('Tool: one of the tools on the tools page ("Prepare"). If another tool is in the spindle, '
             '**the machine goes up and waits until you have changed it and press Resume.**'),
    }

    def __init__(self, gcode = ""):
        super().__init__(gcode)
        self.update_name()

    def create_gcode(self):
        # classic G-code form, Klipper would read "M6 T=1" as T = "=1"
        return f"M6 T{self.tool_number()}"

    def read_gcode(self, gcode):
        for part in gcode.split()[1:]:
            if part.upper().startswith("T"):
                try:
                    self.params["T"][1] = int(float(part[1:].lstrip("=")))
                except ValueError:
                    pass # keep the default for a broken value
        self.update_name()

    def update_parameter(self, key, value):
        super().update_parameter(key, value)
        self.update_name()

    def set_values(self, values):
        super().set_values(values)
        self.params["T"][1] = int(float(self.params["T"][1]))
        self.update_name()

    def tool_after(self, tool_number):
        return self.tool_number()

    def program_gcode(self, tool, parents = ()):
        # tool: the selected one with its cutting data for the program's material (None: the library can't give it,
        # the machine uses the tool it has stored). The definition is written into every job
        if tool is None:
            return self.create_gcode()
        return f"; T{tool.number}: {tool.name} in {tool.material}\n{tool.create_gcode()}\n{self.create_gcode()}"

    def save_warning(self, tool, parents = ()):
        if tool is None:
            return tr("no tool data written, the machine uses the T{number} it has stored.").format(
                number=self.tool_number())
        return None

    def tool_number(self):
        return int(self.params["T"][1])

    def update_name(self):
        # show the tool in the program list, e.g. "Tool Change: T1"
        self.name = f"{CycleToolChange.name}: T{self.tool_number()}"

    def paint_icon(self, painter):
        # an end mill: shank and fluted cutter, gray like the tool on the tools page
        painter.setPen(cycleIcon.pen(cycleIcon.OUTLINE, 0.8))
        painter.setBrush(QColor(*self.color))
        painter.drawRect(QRectF(5.5, 0.5, 5, 7))
        painter.setBrush(QColor(*self.color).darker(140))
        painter.drawRect(QRectF(5.5, 7.5, 5, 8))
        painter.setPen(cycleIcon.pen(QColor(230, 232, 235), 1))
        for y in (9, 12):
            painter.drawLine(QPointF(6, y + 2), QPointF(10, y))
