import numpy as np


def rotation_x(degrees):
    c, s = np.cos(np.deg2rad(degrees)), np.sin(np.deg2rad(degrees))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rotation_y(degrees):
    c, s = np.cos(np.deg2rad(degrees)), np.sin(np.deg2rad(degrees))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rotation_z(degrees):
    c, s = np.cos(np.deg2rad(degrees)), np.sin(np.deg2rad(degrees))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class Frame:
    """
    Where the program coordinates of a cycle lie on the part after Rotate_Axes A B C around the point X Y Z, in the
    coordinates of the part at all axes 0. The point is the new program zero:
        part = point + Rz(C) * Rx(A) * Ry(B) * program
    With all angles 0 the original zero is back and the point doesn't count.
    It is what Macros/rotary_frame.py does on the machine, seen from the part. The axis positions and the tool length
    cancel out, so the views don't need the calibration of the machine.
    """
    def __init__(self, a = 0.0, b = 0.0, c = 0.0, x = 0.0, y = 0.0, z = 0.0):
        self.a = a
        self.b = b
        self.c = c
        self.point = np.array([x, y, z] if self.turned() else [0, 0, 0], dtype=float)
        self.rotation = rotation_z(c) @ rotation_x(a) @ rotation_y(b)

    def turned(self):
        return self.a != 0 or self.b != 0 or self.c != 0

    def tool_axis(self):
        # direction of program +Z on the part, from the material towards the tool
        return self.rotation[:, 2]

    def matrix(self):
        # 3 x 4 matrix from program to part coordinates
        return np.column_stack((self.rotation, self.point))

    def to_program(self, points):
        # array of part coordinates to program coordinates
        return (np.asarray(points) - self.point) @ self.rotation


IDENTITY = Frame()
