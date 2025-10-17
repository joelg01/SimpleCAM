from Backend.cycle import Cycle
class CycleMillLine(Cycle):
    name = "Mill Line"
    code = "Mill_Line"
    params = {
        "X_START": ["X Start Position", 0],
        "Y_START": ["Y Start Position", 0],
        "X_END": ["X End Position", 0],
        "Y_START": ["Y End Position", 0],
        "Z": ["Z Position", 5],
        "STOCK_XY": ["Stock in XY", 10],
        "STOCK_Z": ["Stock in Z", 5]
    }
    def __init__(self):
        super().__init__()
        # Declare Variables with Default Values

    def create_gcode(self):
        gcode  = self.code
        for key in self.params.keys():
            gcode += " " + key + self.params[key][1]
        print(gcode)
        return  gcode