from Backend.cycle import Cycle


class CycleCustomGcode(Cycle):
    """
    One line of free G-code (e.g. M6 T1, G4 P1000 or a macro without its own cycle class).
    Program.load() also uses it for every line without a matching cycle, so those lines are written back unchanged.
    It is not visualized, shifted or rotated.
    """
    name = "Custom Gcode"
    code = "Custom_Gcode"
    _default_params = {
        "GCODE": ["G-Code", ""]
    }

    def __init__(self, gcode = ""):
        super().__init__()
        self.update_parameter("GCODE", gcode)

    def read_gcode(self, gcode):
        return # the whole line is the parameter, see __init__

    def create_gcode(self):
        return self.params["GCODE"][1]

    def update_parameter(self, key, value):
        self.params[key][1] = str(value).strip()
        parts = self.params["GCODE"][1].split()
        # show the command in the program list, e.g. "Custom: M6"
        self.name = "Custom: " + parts[0] if parts else CycleCustomGcode.name
