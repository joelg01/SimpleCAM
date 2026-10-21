import numpy as np

TOOL_RADIUS = 2.5 # default for cycles without a tool change before them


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

    def start_end(self, params, extend = 0):
        # start and end point in scene coordinates (Y flipped), optionally extended by "extend" on both ends
        start = np.array([params["X_START"][1], -params["Y_START"][1]])
        end = np.array([params["X_END"][1], -params["Y_END"][1]])
        dir = end - start
        length = np.linalg.norm(dir)
        dir = dir / length if length > 0 else np.array([1.0, 0.0]) # length 1
        perp = np.array([dir[1], -dir[0]]) #perpendicular Vector (90° in real, -90° in visu)
        start = start - dir * extend
        end = end + dir * extend
        return [start, end, dir, perp]
