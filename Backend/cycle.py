import copy
from pprint import pprint

from Backend.cyclehelper import CycleHelper


class Cycle:
    name = "Default Cycle"
    code = "Default_Cycle"
    _default_params = {}
    def __init__(self, gcode = ""):
        super().__init__()
        self.params = copy.deepcopy(self._default_params)
        if gcode != "":
            self.read_gcode(gcode)
        self.helper = CycleHelper()

    def create_gcode(self):
        gcode = self.code
        for key in self.params.keys():
            gcode += " " + key + "=" + str(self.params[key][1])
        print(gcode)
        return gcode

    def read_gcode(self, gcode):
        parts = gcode.split()
        parts.pop(0)
        for para in parts:
            if "=" not in para:
                continue
            key, value = para.split("=", 1)
            try:
                value = float(value)
            except ValueError:
                pass # keep non-numeric values as text
            if key in self.params:
                self.params[key][1] = value
            else:
                # parameter unknown to the class (e.g. written by hand), keep it so saving writes it back
                self.params[key] = [key, value]

    def update_parameter(self, key, value):
        self.params[key][1] = value

    def paint_xy(self, scene, highlight = False):
        return

    def paint_xz(self, scene, highlight = False):
        return

    def shift(self, shift_x, shift_y, shift_z):
        return

    def rotate(self, angle_deg, rotate_start):
        return