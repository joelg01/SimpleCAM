import copy

from Backend.cycle import Cycle
class CycleMillCircularPocket(Cycle):
    name = "Circular Pocket"
    code = "Mill_Circular_Pocket"
    _default_params = {
        "X_START": ["X Middle Position", 0],
        "Y_START": ["Y Middle Position", 0],
        "DIAMETER": ["Diameter", 0],
        "Z": ["Z Position", 5],
        "STOCK_Z": ["Stock in Z", 5],
        "HELIX_RATIO": ["Helix Ratio", 0.6]
    }
    def __init__(self):
        super().__init__()
        self.params = copy.deepcopy(self._default_params)

