import copy


class Cycle:
    name = "Default Cycle"
    code = "Default_Cycle"
    _default_params = {}
    def __init__(self):
        super().__init__()
        self.params = copy.deepcopy(self._default_params)

    def create_gcode(self):
        return "# Default_Cycle"

    def update_parameter(self, key, value):
        self.params[key][1] = value

    def paint(self, scene):
        return None
