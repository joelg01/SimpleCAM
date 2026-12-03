import numpy as np

from Backend.profilePath import Segment, left_normal, unit


# Turns a smooth curve (spline, ellipse) into arcs and lines, so that it can be milled with G1/G2/G3.

FIT_TOLERANCE = 0.005 # largest distance between the curve and its arcs
MAX_DEPTH = 12 # how often a piece of the curve can be halved
STRAIGHT = 1e-5 # an arc that bends less than this is a line
SAMPLES = 8


def tangent_arc(start, tangent, end):
    # arc from start to end that leaves start in the direction tangent, a line if it would be nearly straight
    chord = end - start
    length = np.linalg.norm(chord)
    curvature = 2 * np.dot(left_normal(tangent), chord) / length ** 2
    if abs(curvature) * length ** 2 / 8 < STRAIGHT:
        return Segment(start, end)
    return Segment(start, end, start + left_normal(tangent) / curvature, curvature > 0)


def biarc(start, tangent_start, end, tangent_end):
    # two arcs with a common tangent where they meet, None if they don't exist
    chord = end - start
    both = tangent_start + tangent_end
    a = 2 * (1 - np.dot(tangent_start, tangent_end))
    b = np.dot(chord, both)
    if abs(a) < 1e-9:
        if b < 1e-12:
            return None
        d = np.dot(chord, chord) / (2 * b)
    else:
        d = (-b + np.sqrt(b * b + a * np.dot(chord, chord))) / a
    middle = (start + end + d * (tangent_start - tangent_end)) / 2
    if min(np.linalg.norm(middle - start), np.linalg.norm(end - middle)) < 1e-9:
        return None
    return [tangent_arc(start, tangent_start, middle), tangent_arc(end, -tangent_end, middle).reversed()]


def distance_to(segment, point):
    # to the full line or circle, enough for the short pieces of a fit
    if segment.is_arc():
        return abs(np.linalg.norm(point - segment.center) - segment.radius())
    return abs(np.dot(left_normal(unit(segment.end - segment.start)), point - segment.start))


def fit(curve, u0, u1, depth = 0):
    """Segments along curve from u0 to u1. curve(u) returns the point and the derivative (may be zero)."""
    (start, d0), (end, d1) = curve(u0), curve(u1)
    points = [curve(u)[0] for u in np.linspace(u0, u1, SAMPLES + 1)[1:-1]]
    size = max(np.linalg.norm(point - start) for point in points + [end])
    if size < 1e-4:
        return []
    closed = np.linalg.norm(end - start) < 1e-9
    if depth >= MAX_DEPTH:
        return [] if closed else [Segment(start, end)]
    if not closed:
        # a derivative can vanish at the end of a spline, the next point shows the direction
        t0 = unit(d0) if np.linalg.norm(d0) > 1e-9 else unit(points[0] - start)
        t1 = unit(d1) if np.linalg.norm(d1) > 1e-9 else unit(end - points[-1])
        if all(distance_to(Segment(start, end), point) < STRAIGHT for point in points):
            return [Segment(start, end)]
        pieces = biarc(start, t0, end, t1)
        if (pieces is not None and all(not p.is_arc() or p.sweep() < np.pi / 2 for p in pieces)
                and all(min(distance_to(p, point) for p in pieces) < FIT_TOLERANCE for point in points)):
            return pieces
    middle = (u0 + u1) / 2
    return fit(curve, u0, middle, depth + 1) + fit(curve, middle, u1, depth + 1)
