import numpy as np


class CycleHelper:

    def set_transparency(self, highlight):
        if highlight:
            return 220
        else:
            return 100

    def create_rot_matrix(self, angle_deg):
        theta = np.deg2rad(angle_deg)
        R = np.array([
            [np.cos(theta), -np.sin(theta)],
            [np.sin(theta), np.cos(theta)]
        ])
        return R