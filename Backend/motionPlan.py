"""
How long moves take with acceleration, for the time of the simulation. It plans like the controllers do: the tool only
stops where it has to, through a corner it runs at the speed the corner allows (the formula and the default
square_corner_velocity of Klipper), and it brakes early enough for every corner and stop ahead.
"""
import math
from collections import namedtuple

CORNER_SPEED = 5.0 # mm/s through a 90 degree corner, the default of Klipper (GRBL and LinuxCNC are similar)

# length in mm, speed in mm/s, acceleration in mm/s², start and end: unit vectors of the direction the move begins and
# ends with
Motion = namedtuple("Motion", ["length", "speed", "acceleration", "start", "end"])


def corner_speed2(before, after):
    # the square of the speed the corner between two moves allows
    slowest = min(before.speed, after.speed) ** 2
    cosine = -sum(a * b for a, b in zip(before.end, after.start)) # 1: straight back, -1: straight on
    if cosine > 0.999999:
        return 0.0
    if cosine < -0.999999:
        return slowest
    half = math.sqrt(0.5 * (1 - cosine))
    factor = half / (1 - half) * CORNER_SPEED ** 2 * (math.sqrt(2) - 1)
    return min(slowest, factor)


def durations(motions):
    """The seconds of each Motion of a list, None in it is a stop."""
    count = len(motions)
    limits = [0.0] * (count + 1) # square of the speed at the start of each move, 0 beside a stop
    for k in range(1, count):
        if motions[k - 1] is not None and motions[k] is not None:
            limits[k] = corner_speed2(motions[k - 1], motions[k])
    for k in range(count - 1, -1, -1): # brake for what comes
        if motions[k] is not None:
            limits[k] = min(limits[k], limits[k + 1] + 2 * motions[k].acceleration * motions[k].length)
    result = []
    for k, motion in enumerate(motions):
        if motion is None:
            result.append(0.0)
            continue
        length, speed, acceleration = motion[:3]
        limits[k + 1] = min(limits[k + 1], limits[k] + 2 * acceleration * length) # no faster than it can get
        start2, end2 = limits[k], limits[k + 1]
        peak2 = min(speed ** 2, acceleration * length + (start2 + end2) / 2)
        peak = math.sqrt(peak2)
        ramps = (2 * peak - math.sqrt(start2) - math.sqrt(end2)) / acceleration
        cruise = max(length - (2 * peak2 - start2 - end2) / (2 * acceleration), 0.0)
        result.append(ramps + cruise / peak)
    return result
