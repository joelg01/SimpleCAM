from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, Qt

from Backend import cycleIcon
from Backend.cycle import Cycle
from Backend.rotaryFrame import IDENTITY
from Backend.i18n import tr


class CycleResetRotation(Cycle):
    """Turns all rotary axes back to 0 with the Klipper macro Reset_Rotation (Macros/CNC_Mill/Rotary.cfg)."""
    name = tr("Reset Rotation")
    code = "Reset_Rotation"
    color = (90, 100, 115) # dark gray, back to the unturned position
    other = True
    description = tr('Turns all rotary axes back to 0. The following cycles use the original coordinates of the part again.')

    def frame_after(self, frame):
        return IDENTITY

    def paint_icon(self, painter):
        # turning back, with the zero position in the middle
        cycleIcon.turn_arrow(painter, QColor(*self.color), clockwise = False)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(*self.color))
        painter.drawEllipse(QPointF(cycleIcon.CENTER, cycleIcon.CENTER), 1.6, 1.6)
