"""
Where the tool of the machine is in the coordinates of the program and of the part, from the status Moonraker reports
(the subscribed printer objects of Frontend/moonraker.py)
"""
from collections import namedtuple

import numpy as np

from Backend.rotaryFrame import IDENTITY, Frame, rotation_y

# program: tool tip in program coordinates (what G-code would move to), frame: the rotary position of the machine as a
# Frame of the views, part: the tool tip on the part (what the views draw), axis: direction from the tip up the tool,
# zero: machine coordinates of the active work zero with all axes at 0, without the tool length (like the datums),
# length: the tool length the machine uses
ToolPosition = namedtuple("ToolPosition", ["program", "machine", "frame", "part", "axis", "zero", "length"])


def xyz(values):
    return np.array([float(v) for v in list(values)[:3]])


def machine_frame(status):
    # the Frame of the rotary axes as [rotary_frame] reports them, IDENTITY without the extra or with all angles 0
    rotary = status.get("rotary_frame")
    if not rotary or not rotary.get("active"):
        return IDENTITY
    point = rotary.get("point") or [0, 0, 0]
    return Frame(float(rotary.get("a", 0)), float(rotary.get("b", 0)), float(rotary.get("c", 0)), *map(float, point))


def tool_position(status):
    """
    The ToolPosition of the live position of the machine, None while the status lacks a part of it.
    The live position (motion_report) is in machine coordinates, after the move transform of Macros/rotary_frame.py:
        machine = offset + R_B * rotated
    The extra doesn't report its offset, but its position is the inverse of the toolhead position, so
        offset = toolhead - R_B * rotary position
    The program position is the rotated one without the work offset (G92 and the tool length):
        program = rotated - (gcode_move.position - gcode_move.gcode_position)
    """
    live = status.get("motion_report", {}).get("live_position")
    move = status.get("gcode_move", {})
    if live is None or move.get("position") is None or move.get("gcode_position") is None:
        return None
    machine = xyz(live)
    rotated = machine
    frame = machine_frame(status)
    rotary = status.get("rotary_frame")
    toolhead = status.get("toolhead", {}).get("position")
    if frame is not IDENTITY and toolhead is not None and rotary.get("position"):
        matrix = rotation_y(frame.b)
        reported = rotary["position"]
        offset = xyz(toolhead) - matrix @ xyz((reported["x"], reported["y"], reported["z"]))
        rotated = matrix.T @ (machine - offset)
    work_offset = xyz(move["position"]) - xyz(move["gcode_position"]) # G92 and the tool length, the same while turned
    program = rotated - work_offset
    part = frame.point + frame.rotation @ program
    length = float((move.get("homing_origin") or [0, 0, 0])[2]) # SET_GCODE_OFFSET Z of M6
    return ToolPosition(program, machine, frame, part, frame.tool_axis(), work_offset - (0, 0, length), length)


def active_tool(status):
    # number of the tool selected with M6 on the machine, None without one (-1 while M6 waits for the change)
    variables = status.get("save_variables", {}).get("variables") or {}
    tool = variables.get("active_tool")
    try:
        return int(tool) if int(tool) > 0 else None
    except (TypeError, ValueError):
        return None


def tool_radius(status, number):
    return tool_value(status, number, "radius")


def tool_value(status, number, key):
    # a value of the tool in the tool table of the machine, None if it isn't there (JSON keys of the table are text)
    table = (status.get("save_variables", {}).get("variables") or {}).get("tool_table") or {}
    entry = table.get(str(number), table.get(number)) if number is not None else None
    try:
        return float(entry[key])
    except (TypeError, KeyError, ValueError):
        return None
