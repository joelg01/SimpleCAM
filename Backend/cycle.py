class Cycle:
    name = "Default Cycle"
    code = "Default_Cycle"
    params = {}
    def __init__(self):
        super().__init__()

    def create_gcode(self):
        return "# Default_Cycle"