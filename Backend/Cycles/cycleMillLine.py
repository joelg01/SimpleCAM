import copy

from Backend.cycle import Cycle
class CycleMillLine(Cycle):
    name = "Mill Line"
    code = "Mill_Line"
    _default_params  = {
        "X_START": ["X Start Position", "0"],
        "Y_START": ["Y Start Position", "0"],
        "X_END": ["X End Position", "0"],
        "Y_END": ["Y End Position", "0"],
        "Z": ["Z Position", "5"],
        "STOCK_XY": ["Stock in XY", "10"],
        "STOCK_Z": ["Stock in Z", "5"]
    }
    def __init__(self):
        super().__init__()
        self.params = copy.deepcopy(self._default_params)

    def create_gcode(self):
        gcode  = self.code
        for key in self.params.keys():
            gcode += " " + key + self.params[key][1]
        print(gcode)
        return  gcode

    def update_parameter (self, key, value):
        self.params[key][1] = value

