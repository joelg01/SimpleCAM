import copy

from Backend.cycle import Cycle
class CycleMillOpenRectPocket(Cycle):
    name = "Open Rect Pocket"
    code = "Mill_Open_Rect_Pocket"
    _default_params = {
        "X_START": ["X Start Position", 0],
        "Y_START": ["Y Start Position", 0],
        "X_END": ["X End Position", 0],
        "Y_END": ["Y End Position", 0],
        "Z": ["Z Position", 5],
        "CORNER_RADIUS": ["Corner Radius", 5],
        "STOCK_XY": ["Stock in XY", 10],
        "STOCK_Z": ["Stock in Z", 5]
    }
    def __init__(self):
        super().__init__()
        self.params = copy.deepcopy(self._default_params)

