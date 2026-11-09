from Backend.cycle import Cycle
from Backend.rotaryFrame import IDENTITY


class CycleResetRotation(Cycle):
    """Turns all rotary axes back to 0 with the Klipper macro Reset_Rotation (Macros/CNC_Mill/Rotary.cfg)."""
    name = "Reset Rotation"
    code = "Reset_Rotation"
    other = True
    description = 'Turns all rotary axes back to 0. The following cycles use the original coordinates of the part again.'

    def frame_after(self, frame):
        return IDENTITY
