# Rotated work coordinate system for indexed rotary axes.
#
# A turns the table around X, C is mounted on the A axis and turns the part around Z, B tilts the head around Y.
# Directions follow ISO: a positive angle is the right hand rule for the tool relative to the part. A and C move the
# part, so the table itself turns the opposite way (+C is clockwise seen from above). The axes turn, stop, and then the part is milled.
#
# The Klipper position (G-code position + work zero + tool length) is turned as a whole just before the move:
#     machine = P_out + v + R_B * (position - zero - v)
# The rotation point is the new program zero: the program is measured from where the table puts that point.
# Only B turns the program axes, so program Z stays along the tool. A and C only move the rotation point with the table,
# the program stays parallel to the machine axes.
# zero   machine position of the work zero with all axes at 0, without tool length
# P_in   machine position of the rotation point with all axes at 0
# P_out  where the table puts that point: A_axis + R_A * (C_axis + R_C * (P_in - C_axis) - A_axis)
# v      tool length zero relative to the head pivot, at B=0
# R_A, R_C turn the part: right hand rotations by -A and -C
# The work zero and tool length are not changed, so at A=B=C=0 this is the plain position and the old zero is back.
#
# Install: link this file to klippy/extras/rotary_frame.py and restart the Klipper service.
# [rotary_frame] has to be below [skew_correction] in the config: the transform registered last runs first.

import math


def rotation_x(degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [[1., 0., 0.], [0., c, -s], [0., s, c]]


def rotation_y(degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [[c, 0., s], [0., 1., 0.], [-s, 0., c]]


def rotation_z(degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [[c, -s, 0.], [s, c, 0.], [0., 0., 1.]]


def multiply(m, n):
    return [[sum(m[i][k] * n[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def apply(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def add(a, b):
    return [x + y for x, y in zip(a, b)]


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


IDENTITY = rotation_x(0.)


class RotaryFrame:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.next_transform = None
        self.gcode_move = None
        self.head_tool_zero = self._optional_pair(config, 'head_tool_zero_x', 'head_tool_zero_z')
        self.a_axis = self._optional_pair(config, 'a_axis_y', 'a_axis_z')
        self.c_axis = self._optional_pair(config, 'c_axis_x', 'c_axis_y')
        self.angles = [0., 0., 0.]
        self.point = [0., 0., 0.] # rotation point of the last SET_ROTARY_FRAME, from the work zero at all axes 0
        self.matrix = IDENTITY
        self.offset = [0., 0., 0.]
        self.zero = None # machine position of the work zero without tool length, while the axes are turned
        self.printer.register_event_handler("klippy:connect", self._handle_connect)
        gcode = self.printer.lookup_object('gcode')
        gcode.register_command('SET_ROTARY_FRAME', self.cmd_SET_ROTARY_FRAME,
                               desc="Turn the work coordinate system for the rotary axes")
        gcode.register_command('ROTARY_FRAME_RETRACT', self.cmd_ROTARY_FRAME_RETRACT,
                               desc="Raise Z to an absolute machine height")
        gcode.register_command('ROTARY_FRAME_MOVE', self.cmd_ROTARY_FRAME_MOVE,
                               desc="Move to absolute machine coordinates, past the rotary frame")

    def _optional_pair(self, config, first, second):
        values = config.getfloat(first, None), config.getfloat(second, None)
        return None if values[0] is None or values[1] is None else values

    def _handle_connect(self):
        self.gcode_move = self.printer.lookup_object('gcode_move')
        self.next_transform = self.gcode_move.set_move_transform(self, force=True)

    def active(self):
        return any(angle != 0. for angle in self.angles)

    # Move transform
    def move(self, newpos, speed):
        machine = add(self.offset, apply(self.matrix, newpos[:3]))
        self.next_transform.move(machine + list(newpos[3:]), speed)

    def get_position(self):
        position = self.next_transform.get_position()
        relative = sub(position[:3], self.offset)
        inverse = [[self.matrix[j][i] for j in range(3)] for i in range(3)]
        return apply(inverse, relative) + list(position[3:])

    def get_status(self, eventtime):
        position = self.get_position()
        return {
            'a': self.angles[0], 'b': self.angles[1], 'c': self.angles[2],
            'active': self.active(),
            'has_a': self.a_axis is not None,
            'has_b': self.head_tool_zero is not None,
            'has_c': self.c_axis is not None,
            # like toolhead.position, but in the rotated system: macros that write G92 need this one
            'position': {'x': position[0], 'y': position[1], 'z': position[2]},
            # the handwheel passes it on when it turns one axis, so the program zero stays where it is
            'point': list(self.point),
            # machine coordinates (without work zero, tool length and rotary frame), what ROTARY_FRAME_MOVE takes
            'machine_position': list(self.next_transform.get_position()[:3]),
        }

    # Commands
    def cmd_SET_ROTARY_FRAME(self, gcmd):
        a = gcmd.get_float('A', self.angles[0])
        b = gcmd.get_float('B', self.angles[1])
        c = gcmd.get_float('C', self.angles[2])
        point = [gcmd.get_float('X', 0.), gcmd.get_float('Y', 0.), gcmd.get_float('Z', 0.)]
        for angle, calibration, name in ((a, self.a_axis, 'a_axis_y and a_axis_z'),
                                         (b, self.head_tool_zero, 'head_tool_zero_x and head_tool_zero_z'),
                                         (c, self.c_axis, 'c_axis_x and c_axis_y')):
            if angle != 0. and calibration is None:
                raise gcmd.error("rotary_frame: set %s in the config first" % (name,))

        # the work zero of all axes at 0, a zero set while turned is only valid until the next call
        base = self.gcode_move.base_position
        tool = self.gcode_move.homing_position[2]
        if self.zero is None:
            self.zero = [base[0], base[1], base[2] - tool]
        base[0], base[1], base[2] = self.zero[0], self.zero[1], self.zero[2] + tool

        self.angles = [a, b, c]
        if not self.active():
            point = [0., 0., 0.] # straight again: the original zero, not a shifted one
        self.point = point
        self.matrix, self.offset = self._calculate(point)
        if not self.active():
            self.zero = None
        self.gcode_move.reset_last_position()

    def cmd_ROTARY_FRAME_RETRACT(self, gcmd):
        z = gcmd.get_float('Z')
        speed = gcmd.get_float('SPEED', 25., above=0.)
        position = list(self.next_transform.get_position())
        position[2] = max(position[2], z)
        self.next_transform.move(position, speed)
        self.gcode_move.reset_last_position()

    def cmd_ROTARY_FRAME_MOVE(self, gcmd):
        # axes that aren't given stay where they are, SPEED in mm/s
        speed = gcmd.get_float('SPEED', 25., above=0.)
        position = list(self.next_transform.get_position())
        for index, axis in enumerate('XYZ'):
            position[index] = gcmd.get_float(axis, position[index])
        self.next_transform.move(position, speed)
        self.gcode_move.reset_last_position()

    def _calculate(self, point):
        a, b, c = self.angles
        p_in = add(self.zero, point)
        a_axis = [0., self.a_axis[0], self.a_axis[1]] if self.a_axis else [0., 0., 0.]
        c_axis = [self.c_axis[0], self.c_axis[1], 0.] if self.c_axis else [0., 0., 0.]
        v = [self.head_tool_zero[0], 0., self.head_tool_zero[1]] if self.head_tool_zero else [0., 0., 0.]
        r_a, r_b, r_c = rotation_x(-a), rotation_y(b), rotation_z(-c)
        on_c = add(c_axis, apply(r_c, sub(p_in, c_axis)))
        p_out = add(a_axis, apply(r_a, sub(on_c, a_axis)))
        offset = sub(add(sub(p_out, apply(r_b, v)), v), apply(r_b, self.zero))
        return r_b, offset


def load_config(config):
    return RotaryFrame(config)
