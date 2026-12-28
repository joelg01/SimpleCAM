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

    def turned_by(self, axis, degrees, center):
        """
        The frame of the same program after the table axis A or C has turned on by an angle, with its point turned around
        center (a point on that axis, in part coordinates): the cuts lie on the part turned around it.
        With all angles back at 0 the machine uses the original zero, so the point of such a frame isn't 0 but where the
        program would have to be: machine() is the frame to turn to and offset() what its positions have to be shifted by
        """
        angles = {"a": self.a, "b": self.b, "c": self.c}
        angles[axis.lower()] = round(angles[axis.lower()] + degrees, 4) + 0.0
        frame = Frame(**angles)
        center = np.asarray(center, dtype=float)
        frame.point = np.round(center + frame.rotation @ self.rotation.T @ (self.point - center), 4) + 0.0
        return frame

    def machine(self):
        return self if self.turned() else IDENTITY

    def offset(self):
        # shift of the program positions in the frame machine()
        return (0.0, 0.0, 0.0) if self.turned() else tuple(self.point.tolist())

    def seen_from(self, view):
        # this frame in the program coordinates of the frame view instead of those of the part
        return SeenFrame(self, view) if view.turned() else self

    def to_program(self, points):
        # array of part coordinates to program coordinates
        return (np.asarray(points) - self.point) @ self.rotation


class SeenFrame(Frame):
    """A frame in the coordinates of another one (view), not turned if both are the same."""
    def __init__(self, frame, view):
        self.a, self.b, self.c = frame.a, frame.b, frame.c
        self.rotation = view.rotation.T @ frame.rotation
        self.point = view.rotation.T @ (frame.point - view.point)
        self._turned = not (np.allclose(self.rotation, np.eye(3), atol=1e-9) and np.allclose(self.point, 0, atol=1e-9))
        if not self._turned:
            self.rotation, self.point = np.eye(3), np.zeros(3)

    def turned(self):
        return self._turned


IDENTITY = Frame()
