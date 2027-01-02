import math
from functools import lru_cache

import numpy as np

from Backend.toolpath import SAVE_DISTANCE_Z, TRAVEL_FEED
from Backend.i18n import tr


# The moves of the parametric cycles, written into a Toolpath (Backend/toolpath.py). These are the Klipper cycle macros
# moved into the CAM: the same passes, the same order and the same feeds, so a change here changes what the machine
# does. p: the parameter values of the cycle (key: value), t: the ToolData of the active tool.

SAFE_DISTANCE_XY = 2 # the tool goes down this far beside the material
Z_HOP = 0.2 # lift over the floor between two passes
STARTING_DISTANCE = 0.2 # the helix starts this far above the material


class ToolData:
    """The values of a Tool (Backend/tool.py) the cycles use, the RPM and feeds like the Tool macro calculates them."""
    def __init__(self, tool):
        values = tool.values
        self.tool = tool
        self.r_tool = values["diameter"] / 2
        self.a = values["cutting_area"]
        self.step_z = values["step_z"]
        self.rpm, self.feed, self.feed_finish, self.feed_plunge = tool.speed_and_feed()
        if self.r_tool <= 0 or self.step_z <= 0 or self.a <= 0:
            raise ValueError(tr("T{number} needs a diameter, Step Z and cutting cross-section above 0.").format(number=tool.number))
        if self.feed <= 0 or self.feed_finish <= 0 or self.feed_plunge <= 0:
            raise ValueError(tr("T{number} needs feeds above 0 (feed per tooth, finishing and plunge).").format(number=tool.number))


def z_save(p):
    return max(SAVE_DISTANCE_Z, p["Z"] + p["STOCK_Z"] + SAVE_DISTANCE_Z)


def overtravel_line(p):
    # (x1, y1, z1, x2, y2, z2): Start and End moved outwards along the line by the overtravels (not below 0), the floor
    # from Z at Start to Z_END at End continued straight, like Mill_Line and Mill_Slot mill it
    x1, y1, x2, y2 = p["X_START"], p["Y_START"], p["X_END"], p["Y_END"]
    z1 = p["Z"]
    z2 = p.get("Z_END", z1)
    before, after = max(p.get("OVERTRAVEL_START", 0), 0), max(p.get("OVERTRAVEL_END", 0), 0)
    length = math.hypot(x2 - x1, y2 - y1)
    if length == 0 or not (before or after):
        return x1, y1, z1, x2, y2, z2
    ux, uy, slope = (x2 - x1) / length, (y2 - y1) / length, (z2 - z1) / length
    return (x1 - ux * before, y1 - uy * before, z1 - slope * before if z2 != z1 else z1,
            x2 + ux * after, y2 + uy * after, z2 + slope * after if z2 != z1 else z2)


def ceil(value):
    return int(math.ceil(value))


def finish_allowance(p, cutting_area):
    # the material the roughing leaves on the walls: FINISH_ALLOWANCE, but at most what a finishing pass at the full
    # height of the wall (Stock in Z) can take with the cutting cross-section of the tool
    allowance = p["FINISH_ALLOWANCE"]
    if p["STOCK_Z"] > 0:
        allowance = min(allowance, cutting_area / p["STOCK_Z"])
    return allowance


def finish_offsets(p):
    # distances of the finishing passes from the finished wall. The roughing leaves FINISH_ALLOWANCE (the cycles
    # calculate it as if the wall were that much further towards the material), every finishing pass runs at the
    # finished wall: the first takes off the allowance, the others are spring passes
    allowance, passes = p["FINISH_ALLOWANCE"], round(p["FINISH_PASSES"])
    if allowance < 0:
        raise ValueError(tr("Finishing Allowance ({value}) must not be negative.").format(value=f"{allowance:g}"))
    if passes < 0:
        raise ValueError(tr("Finishing Passes ({value}) must not be negative.").format(value=passes))
    return [0.0] * passes


def finish(path):
    # turns off the spindle at the end of a cycle, unless the next start keeps it running (Toolpath.stop_spindle)
    path.stop_spindle()


def drill_hole(path, p, t):
    drill_holes(path, [(p["X"], p["Y"])], p, t)


def drill_holes(path, points, p, t):
    # pecks a hole at each point in this order, over the material from one to the next
    z0, stock_z = p["Z"], p["STOCK_Z"]
    save = z_save(p)
    passes_z = ceil(stock_z / t.step_z)
    step_z = stock_z / passes_z
    path.start(t.tool, t.rpm, save)
    for x, y in points:
        path.line(x=x, y=y)
        path.line(z=save, f=TRAVEL_FEED)
        for i in range(passes_z):
            z = z0 + (passes_z - 1 - i) * step_z
            path.line(z=z + step_z + 1)
            path.line(z=z, f=t.feed_plunge)
            if z == z0:
                path.dwell(500)
            path.line(z=z + 0.1)
            path.line(z=save, f=TRAVEL_FEED)
    finish(path)


@lru_cache(maxsize=64)
def shortest_way(points):
    # the points (a tuple) in an order with a short way, beginning at the first one: always to the nearest one left, then
    # parts of the way are turned around (2-opt) as long as that makes it shorter
    if len(points) < 3:
        return list(points)
    at = np.array(points, dtype=float)
    distance = np.hypot(*(at[:, None] - at[None]).transpose(2, 0, 1))
    left = np.ones(len(at), dtype=bool)
    order = [0]
    left[0] = False
    while left.any():
        order.append(int(np.argmin(np.where(left, distance[order[-1]], np.inf))))
        left[order[-1]] = False
    order = np.array(order)
    for _ in range(50): # it ends much sooner
        shorter = False
        for i in range(len(order) - 2):
            # turning around order[i + 1 .. j] for every j, the last one has no point after it
            ends = order[i + 2:]
            change = distance[order[i], ends] - distance[order[i], order[i + 1]]
            change[:-1] += distance[order[i + 1], ends[1:]] - distance[ends[:-1], ends[1:]]
            best = int(np.argmin(change))
            if change[best] < -1e-9:
                order[i + 1:i + 3 + best] = order[i + 1:i + 3 + best][::-1].copy()
                shorter = True
        if not shorter:
            break
    return [points[index] for index in order]


def side_passes(stock_xy, stock_z, t, step_z):
    # (count, step) of the passes across Stock in XY, like Mill_Line, Mill_Arc and Mill_Open_Rect_Pocket
    step_xy = min(t.a / min(step_z, stock_z), t.r_tool * 1.5)
    passes_xy = ceil(stock_xy / step_xy)
    return passes_xy, stock_xy / passes_xy


def mill_line(path, p, t):
    # the floor runs straight from Z at Start to Z_END at End, each pass parallel to it, the overtravels lengthen the line
    x1, y1, z0, x2, y2, z_end = overtravel_line(p)
    stock_xy, stock_z = p["STOCK_XY"], p["STOCK_Z"]
    r_tool = t.r_tool
    v12 = [x2 - x1, y2 - y1]
    v12l = (v12[0] ** 2 + v12[1] ** 2) ** 0.5
    v12e = [v12[0] / v12l, v12[1] / v12l]
    v10e = [-v12e[1], v12e[0]]
    p11 = [x1 + v10e[0] * r_tool, y1 + v10e[1] * r_tool]
    p21 = [x2 + v10e[0] * r_tool, y2 + v10e[1] * r_tool]
    allowance = finish_allowance(p, t.a)
    save = z_save({**p, "Z": max(z0, z_end)})
    passes_z = ceil(stock_z / t.step_z)
    step_z = stock_z / passes_z
    passes_xy, step_xy = side_passes(stock_xy - allowance, stock_z, t, step_z)

    def at(point, offset):
        return point[0] + offset * v10e[0], point[1] + offset * v10e[1]

    def cut(above, offset, offset_start, feed):
        # down where the previous pass has cut, sideways to the offset, along Start -> End and back out,
        # above: height over the floor
        path.line(*at(p11, offset_start))
        path.line(z=z0 + above, f=feed)
        path.line(*at(p11, offset))
        path.line(*at(p21, offset), z=z_end + above if z_end != z0 else None) # a flat one as before
        path.line(*at(p21, offset_start))
        path.line(z=max(z0, z_end) + above + Z_HOP, f=TRAVEL_FEED) # back to Start above the floor of this pass

    path.start(t.tool, t.rpm, save)
    path.line(*at(p11, stock_xy + SAFE_DISTANCE_XY))
    path.line(z=save, f=TRAVEL_FEED)
    for i in range(passes_z):
        above = (passes_z - 1 - i) * step_z
        for j in range(passes_xy):
            offset = allowance + (passes_xy - 1 - j) * step_xy
            cut(above, offset, offset + step_xy + SAFE_DISTANCE_XY, t.feed)
    previous = allowance
    for offset in finish_offsets(p):
        cut(0, offset, previous + SAFE_DISTANCE_XY, t.feed_finish)
        previous = offset
    path.line(z=save)
    finish(path)


def mill_arc(path, p, t):
    x1, y1, x2, y2 = p["X_START"], p["Y_START"], p["X_END"], p["Y_END"]
    r_arc, z0, stock_xy, stock_z = p["RADIUS"], p["Z"], p["STOCK_XY"], p["STOCK_Z"]
    over_start, over_end = p["OVERTRAVEL_START"], p["OVERTRAVEL_END"]
    r_tool = t.r_tool
    chord = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    v12e = [(x2 - x1) / chord, (y2 - y1) / chord]
    v_right = [v12e[1], -v12e[0]]
    h = max(r_arc ** 2 - (chord / 2) ** 2, 0) ** 0.5
    c = [(x1 + x2) / 2 + v_right[0] * h, (y1 + y2) / 2 + v_right[1] * h]
    us = [(x1 - c[0]) / r_arc, (y1 - c[1]) / r_arc]
    ue = [(x2 - c[0]) / r_arc, (y2 - c[1]) / r_arc]
    ts = [us[1], -us[0]]
    te = [ue[1], -ue[0]]
    lead = r_tool + SAFE_DISTANCE_XY
    lead_in = over_start + lead
    lead_out = over_end + lead
    allowance = finish_allowance(p, t.a)
    save = z_save(p)
    passes_z = ceil(stock_z / t.step_z)
    step_z = stock_z / passes_z
    passes_xy, step_xy = side_passes(stock_xy - allowance, stock_z, t, step_z)

    def start_point(r, along):
        return c[0] + us[0] * r - ts[0] * along, c[1] + us[1] * r - ts[1] * along

    def end_point(r, along):
        return c[0] + ue[0] * r + te[0] * along, c[1] + ue[1] * r + te[1] * along

    def cut(r, r_back, feed):
        path.line(*start_point(r, lead_in))
        path.line(*start_point(r, over_start))
        path.line(*start_point(r, 0))
        path.arc(False, *end_point(r, 0), 0 - us[0] * r, 0 - us[1] * r, f=feed)
        path.line(*end_point(r, over_end))
        path.line(*end_point(r, lead_out))
        path.line(*end_point(r_back, lead_out))

    def back(z, r_back):
        # back to the Start outside the cut, just above the floor
        path.line(z=z + Z_HOP, f=TRAVEL_FEED)
        path.line(*end_point(r_back, 0))
        path.arc(True, *start_point(r_back, 0), 0 - ue[0] * r_back, 0 - ue[1] * r_back, f=TRAVEL_FEED)
        path.line(*start_point(r_back, lead_in))

    path.start(t.tool, t.rpm, save)
    path.line(*start_point(r_arc + r_tool + stock_xy + SAFE_DISTANCE_XY, lead_in))
    path.line(z=save, f=TRAVEL_FEED)
    for i in range(passes_z):
        z = z0 + (passes_z - 1 - i) * step_z
        for j in range(passes_xy):
            offset = allowance + (passes_xy - 1 - j) * step_xy
            r = r_arc + r_tool + offset
            r_back = r + step_xy + SAFE_DISTANCE_XY
            path.line(*start_point(r_back, lead_in))
            path.line(z=z, f=t.feed)
            cut(r, r_back, t.feed)
            back(z, r_back)
    z = z0
    previous = allowance
    finishing = finish_offsets(p)
    for k, offset in enumerate(finishing):
        if k > 0:
            back(z, r_back) # around the pass just cut
        r = r_arc + r_tool + offset
        r_back = r_arc + r_tool + previous + SAFE_DISTANCE_XY
        path.line(*start_point(r_back, lead_in))
        path.line(z=z, f=t.feed_finish)
        cut(r, r_back, t.feed_finish)
        previous = offset
    path.line(z=z + Z_HOP, f=TRAVEL_FEED)
    path.line(z=save)
    finish(path)


def mill_slot(path, p, t):
    # the floor runs straight from Z at Start to Z_END at End, each pass parallel to it, the overtravels lengthen the slot
    x1, y1, z0, x2, y2, z_end = overtravel_line(p)
    stock_z = p["STOCK_Z"]
    save = z_save({**p, "Z": max(z0, z_end)})
    step_z = min(t.step_z, t.a / (2 * t.r_tool)) # the whole tool width is in contact
    passes_z = ceil(stock_z / step_z)
    step_z = stock_z / passes_z
    path.start(t.tool, t.rpm, save)
    path.line(x=x1, y=y1)
    path.line(z=save, f=TRAVEL_FEED)
    for i in range(passes_z):
        above = (passes_z - 1 - i) * step_z
        path.line(x=x1, y=y1)
        path.line(z=z0 + above, f=t.feed_plunge)
        path.line(x=x2, y=y2, z=z_end + above if z_end != z0 else None, f=t.feed) # a flat one as before
        path.line(z=max(z0, z_end) + above + Z_HOP, f=TRAVEL_FEED) # back to Start above the floor of this pass
    path.line(z=save)
    finish(path)


def mill_face(path, p, t):
    x1, y1, x2, y2 = p["X_START"], p["Y_START"], p["X_END"], p["Y_END"]
    width, z0, stock_z, finish_pass = p["WIDTH"], p["Z"], p["STOCK_Z"], p["FINISH"]
    r_tool = t.r_tool
    edge_overlap = 0.5
    v12 = [x2 - x1, y2 - y1]
    v12l = (v12[0] ** 2 + v12[1] ** 2) ** 0.5
    u = [v12[0] / v12l, v12[1] / v12l]
    n = [-u[1], u[0]]
    length = v12l
    save = z_save(p)
    passes_z = ceil(stock_z / t.step_z)
    step_z = stock_z / passes_z
    step_max = min(t.a / step_z, 0.7 * 2 * r_tool)
    short = min(length, width)
    o_first = min(step_max - r_tool, r_tool - edge_overlap)
    a_out = r_tool + SAFE_DISTANCE_XY

    # path of the tool center as [s, t]: s along Start -> End, t to the left of it
    points = []
    if o_first >= short / 2:
        # narrower than the tool: one pass through the middle along the longer side, from outside to outside
        if length >= width:
            points += [[-a_out, width / 2], [length + a_out, width / 2]]
        else:
            points += [[length / 2, width + a_out], [length / 2, -a_out]]
    else:
        rings = ceil((short / 2 - o_first) / step_max)
        step_xy = (short / 2 - o_first) / rings
        points.append([-a_out, width - o_first])
        for k in range(rings):
            o = o_first + k * step_xy
            o_next = o + step_xy
            points += [[o, width - o], [length - o, width - o], [length - o, o], [o, o], [o, width - o_next]]
        o = short / 2
        for point in [[o, width - o], [length - o, width - o], [length - o, o]]:
            last = points[-1]
            if ((point[0] - last[0]) ** 2 + (point[1] - last[1]) ** 2) ** 0.5 > 0.001:
                points.append(point)

    def xy(point):
        return x1 + point[0] * u[0] + point[1] * n[0], y1 + point[0] * u[1] + point[1] * n[1]

    entry = xy(points[0])
    path.start(t.tool, t.rpm, save)
    path.line(*entry)
    path.line(z=save, f=TRAVEL_FEED)
    for i in range(passes_z):
        z = z0 + (passes_z - 1 - i) * step_z
        f = t.feed_finish if (finish_pass == 1 and i == passes_z - 1) else t.feed
        path.line(*entry, f=TRAVEL_FEED)
        path.line(z=z, f=f)
        for point in points[1:]:
            path.line(*xy(point), f=f)
        path.line(z=z + Z_HOP, f=TRAVEL_FEED)
    path.line(z=save, f=TRAVEL_FEED)
    finish(path)


def mill_open_rect_pocket(path, p, t):
    x1, y1, x2, y2 = p["X_START"], p["Y_START"], p["X_END"], p["Y_END"]
    z0, r_corner, stock_xy, stock_z = p["Z"], p["CORNER_RADIUS"], p["STOCK_XY"], p["STOCK_Z"]
    allowance = finish_allowance(p, t.a)
    r_tool = t.r_tool
    v12 = [x2 - x1, y2 - y1]
    v12l = (v12[0] ** 2 + v12[1] ** 2) ** 0.5
    e = [v12[0] / v12l, v12[1] / v12l]
    n = [-e[1], e[0]]
    save = z_save(p)
    passes_z = ceil(stock_z / t.step_z)
    step_z = stock_z / passes_z
    passes_xy, step_xy = side_passes(stock_xy - allowance, stock_z, t, step_z)

    def walls(d):
        # the tool center in the two corners and the corner radius of its path, the walls d further inside
        w = r_tool + d
        return ([x1 + (n[0] + e[0]) * w, y1 + (n[1] + e[1]) * w], [x2 + (n[0] - e[0]) * w, y2 + (n[1] - e[1]) * w],
                r_corner - w)

    p11, p21, r = walls(0)
    start_line = (p11[0] + (stock_xy + SAFE_DISTANCE_XY + r) * n[0], p11[1] + (stock_xy + SAFE_DISTANCE_XY + r) * n[1])

    def pass_at(z, offset, offset_start, feed):
        path.line(p11[0] + offset_start * n[0] + e[0], p11[1] + offset_start * n[1] + e[1])
        path.line(z=z, f=feed)
        path.line(p11[0] + offset_start * n[0], p11[1] + offset_start * n[1])
        path.line(p11[0] + (offset + r) * n[0], p11[1] + (offset + r) * n[1])
        path.arc(True, p11[0] + offset * n[0] + r * e[0], p11[1] + offset * n[1] + r * e[1], r * e[0], r * e[1])
        path.line(p21[0] + offset * n[0] - r * e[0], p21[1] + offset * n[1] - r * e[1])
        path.arc(True, p21[0] + (offset + r) * n[0], p21[1] + (offset + r) * n[1], r * n[0], r * n[1])
        path.line(p21[0] + offset_start * n[0], p21[1] + offset_start * n[1])
        path.line(p21[0] + offset_start * n[0] - e[0], p21[1] + offset_start * n[1] - e[1])
        path.line(z=z + Z_HOP, f=TRAVEL_FEED)

    path.start(t.tool, t.rpm, save)
    path.line(*start_line)
    path.line(z=save, f=TRAVEL_FEED)
    # roughing: the pocket the allowance smaller at the bottom and both ends, offsets from its bottom
    p11, p21, r = walls(allowance)
    for i in range(passes_z):
        z = z0 + (passes_z - 1 - i) * step_z
        for j in range(passes_xy):
            offset = (passes_xy - 1 - j) * step_xy
            pass_at(z, offset, offset + step_xy + SAFE_DISTANCE_XY + r, t.feed)
    p11, p21, r = walls(0)
    for offset in finish_offsets(p):
        pass_at(z0, offset, stock_xy + SAFE_DISTANCE_XY + r, t.feed_finish)
    path.line(z=save)
    finish(path)


def helix_radius(r_tool, helix_ratio):
    return round(r_tool * helix_ratio, 2)


def mill_circular_pocket(path, p, t):
    x0, y0, r_final = p["X_START"], p["Y_START"], p["DIAMETER"] / 2
    z0, stock_z, helix_ratio = p["Z"], p["STOCK_Z"], p["HELIX_RATIO"]
    r_pocket = r_final - finish_allowance(p, t.a) # of the roughing
    r_tool = t.r_tool
    r_helix = helix_radius(r_tool, helix_ratio)
    stock_xy = r_pocket - r_helix - r_tool
    y1 = y0 - r_helix
    y2 = y0 + r_helix
    pitch = t.a / (2.33 * r_tool)
    feed_helix = t.feed_plunge
    feed = t.feed / 1.5 # the outside of the tool path is faster on the arcs
    save = z_save(p)
    z_start = z0 + stock_z + STARTING_DISTANCE
    passes_z = ceil((stock_z + STARTING_DISTANCE) / t.step_z)
    step_z = (stock_z + STARTING_DISTANCE) / passes_z
    passes_helix = ceil(step_z / pitch)
    pitch = step_z / passes_helix
    step_xy = min(t.a / min(step_z, stock_z), r_tool * 1.5, stock_xy)
    passes_xy = ceil(stock_xy / step_xy)
    step_xy = stock_xy / passes_xy

    path.start(t.tool, t.rpm, save)
    path.line(x0, y0)
    path.line(z=save, f=TRAVEL_FEED)
    path.line(x0, y1, f=feed)
    path.line(z=z_start)
    for i in range(passes_z):
        z = z0 + (passes_z - 1 - i) * step_z
        path.line(x0, y1, f=feed)
        for j in range(passes_helix):
            z_helix = z + (passes_helix - 1 - j) * pitch
            path.arc(True, x0, y2, 0, r_helix, z=z_helix + 0.5 * pitch, f=feed_helix)
            path.arc(True, x0, y1, 0, 0 - r_helix, z=z_helix, f=feed_helix)
        path.arc(True, x0, y2, 0, r_helix, f=feed)
        path.arc(True, x0, y1, 0, 0 - r_helix, f=feed)
        for j in range(passes_xy):
            offset = (passes_xy - 1 - j) * step_xy + r_tool
            path.line(x0 + step_xy, y0 - r_pocket + offset + step_xy)
            path.arc(True, x0 + r_pocket - offset, y0, 0, r_pocket - offset - step_xy)
            path.arc(True, x0, y0 - r_pocket + offset, offset - r_pocket, 0)
        # one whole circle to remove the last bits of roughing
        path.arc(True, x0, y0 + r_pocket - r_tool, 0, r_pocket - r_tool)
        path.arc(True, x0, y0 - r_pocket + r_tool, 0, r_tool - r_pocket)
    r_path = r_pocket - r_tool # where the tool is
    for offset in finish_offsets(p):
        r_finish = r_final - offset - r_tool
        if r_finish != r_path:
            path.line(x0, y0 - r_finish, f=t.feed_finish)
            r_path = r_finish
        path.arc(True, x0, y0 + r_path, 0, r_path, f=t.feed_finish)
        path.arc(True, x0, y0 - r_path, 0, 0 - r_path)
    path.line(y=y0)
    path.line(z=save, f=TRAVEL_FEED)
    finish(path)


def mill_circular_stem(path, p, t):
    x0, y0, r_final = p["X_START"], p["Y_START"], p["DIAMETER"] / 2
    z0, stock_z = p["Z"], p["STOCK_Z"]
    # the roughing leaves the allowance on the stem
    allowance = finish_allowance(p, t.a)
    r_stem = r_final + allowance
    stock_xy = p["STOCK_XY"] - allowance
    r_tool = t.r_tool
    save = z_save(p)
    z_start = z0 + stock_z
    passes_z = ceil(stock_z / t.step_z)
    step_z = stock_z / passes_z
    step_xy = min(t.a / min(step_z, stock_z), r_tool * 1.5, stock_xy)
    passes_xy = ceil(stock_xy / step_xy)
    step_xy = stock_xy / passes_xy
    start_offset = (passes_xy - 1) * step_xy + r_tool
    outside = x0 + r_stem + start_offset + step_xy

    path.start(t.tool, t.rpm, save)
    path.line(x0, y0)
    path.line(z=save, f=TRAVEL_FEED)
    path.line(outside, y0, f=t.feed)
    path.line(z=z_start)
    for i in range(passes_z):
        z = z0 + (passes_z - 1 - i) * step_z
        path.line(outside, y0, f=t.feed)
        path.line(z=z)
        for j in range(passes_xy):
            offset = (passes_xy - 1 - j) * step_xy + r_tool
            r_path = offset + r_stem
            path.arc(True, x0 + step_xy, y0 + r_path, 0 - r_path, 0)
            path.line(x0, y0 + r_path)
            path.arc(True, x0 + r_path, y0, 0, 0 - r_path)
        r_path = r_tool + r_stem
        path.arc(True, x0 - r_path, y0, 0 - r_path, 0)
        path.arc(True, x0 + r_path, y0, 0 + r_path, 0)
    r_path = r_tool + r_stem # where the tool is
    for offset in finish_offsets(p):
        r_finish = r_tool + r_final + offset
        if r_finish != r_path:
            path.line(x0 + r_finish, y0, f=t.feed_finish)
            r_path = r_finish
        path.arc(True, x0 - r_path, y0, 0 - r_path, 0, f=t.feed_finish)
        path.arc(True, x0 + r_path, y0, 0 + r_path, 0)
    path.line(outside, y0, f=t.feed)
    path.line(z=save, f=TRAVEL_FEED)
    finish(path)


def mill_rect_pocket(path, p, t):
    x1, y1, x2, y2 = p["X_START"], p["Y_START"], p["X_END"], p["Y_END"]
    width, r_corner, z0, stock_z, helix_ratio = p["WIDTH"], p["CORNER_RADIUS"], p["Z"], p["STOCK_Z"], p["HELIX_RATIO"]
    r_tool = t.r_tool
    w = r_tool + finish_allowance(p, t.a) # distance of the roughing tool path from the walls
    r = r_corner - w # corner radius of the roughing tool path
    v12 = [x2 - x1, y2 - y1]
    length = (v12[0] ** 2 + v12[1] ** 2) ** 0.5
    v12e = [v12[0] / length, v12[1] / length]
    v10e = [0 - v12e[1], v12e[0]]
    m = [x1 + v12[0] / 2 + v10e[0] * width / 2, y1 + v12[1] / 2 + v10e[1] * width / 2]
    # local coordinates: (a, b) is m + a * u + b * v, u along the long side, A and B half of the roughing tool path's
    # sides
    if length >= width:
        u, half_long, half_short = v12e, length / 2, width / 2
    else:
        u, half_long, half_short = v10e, width / 2, length / 2
    A, B = half_long - w, half_short - w
    v = [0 - u[1], u[0]]
    r_helix = helix_radius(r_tool, helix_ratio)
    h1 = [m[0] - v[0] * r_helix, m[1] - v[1] * r_helix]
    h2 = [m[0] + v[0] * r_helix, m[1] + v[1] * r_helix]
    save = z_save(p)
    z_start = z0 + stock_z + STARTING_DISTANCE
    passes_z = ceil((stock_z + STARTING_DISTANCE) / t.step_z)
    step_z = (stock_z + STARTING_DISTANCE) / passes_z
    pitch = t.a / (2.33 * r_tool)
    passes_helix = ceil(step_z / pitch)
    pitch = step_z / passes_helix
    feed_helix = t.feed_plunge
    feed = t.feed / 1.5
    step_xy = min(t.a / step_z, r_tool * 1.4)
    turns_spiral = ceil((B - r_helix) / step_xy)
    step_spiral = (B - r_helix) / turns_spiral
    arcs = ceil((A - B) / step_xy)
    step_arcs = (A - B) / max(arcs, 1)
    corner_passes = max(ceil((B - r) * 0.4142 / (0.5 * step_xy)), 1)
    step_corner = (B - r) / corner_passes

    def at(a, b, su = u, sv = v):
        return m[0] + su[0] * a + sv[0] * b, m[1] + su[1] * a + sv[1] * b

    def contour(A, B, r, f = None):
        # once around a tool path with the half sides A and B and the corner radius r, from (0, B) to (0, B)
        path.line(*at(-(A - r), B), f=f)
        path.arc(True, *at(-A, B - r), 0 - v[0] * r, 0 - v[1] * r)
        path.line(*at(-A, -(B - r)))
        path.arc(True, *at(-(A - r), -B), u[0] * r, u[1] * r)
        path.line(*at(A - r, -B))
        path.arc(True, *at(A, -(B - r)), v[0] * r, v[1] * r)
        path.line(*at(A, B - r))
        path.arc(True, *at(A - r, B), 0 - u[0] * r, 0 - u[1] * r)
        path.line(*at(0, B))

    path.start(t.tool, t.rpm, save)
    path.line(*h1)
    path.line(z=save, f=TRAVEL_FEED)
    path.line(z=z_start, f=feed)
    for i in range(passes_z):
        z = z0 + (passes_z - 1 - i) * step_z
        # helix at the center down to z, then one full turn at the depth
        for k in range(passes_helix):
            z_helix = z + (passes_helix - 1 - k) * pitch
            path.arc(True, *h2, v[0] * r_helix, v[1] * r_helix, z=z_helix + 0.5 * pitch, f=feed_helix)
            path.arc(True, *h1, 0 - v[0] * r_helix, 0 - v[1] * r_helix, z=z_helix)
        path.arc(True, *h2, v[0] * r_helix, v[1] * r_helix, f=feed)
        path.arc(True, *h1, 0 - v[0] * r_helix, 0 - v[1] * r_helix)
        # spiral out to a circle with radius B
        for k in range(turns_spiral):
            rho = r_helix + k * step_spiral
            path.arc(True, *at(0, rho + step_spiral / 2), v[0] * (rho + step_spiral / 4), v[1] * (rho + step_spiral / 4))
            path.arc(True, *at(0, -(rho + step_spiral)), 0 - v[0] * (rho + step_spiral * 3 / 4),
                     0 - v[1] * (rho + step_spiral * 3 / 4))
        path.arc(True, *at(0, B), v[0] * B, v[1] * B)
        path.arc(True, *at(0, -B), 0 - v[0] * B, 0 - v[1] * B)
        # both ends of the pocket, s = -1 turns u and v by 180 degrees
        for s in (1, -1):
            su = [s * u[0], s * u[1]]
            sv = [s * v[0], s * v[1]]
            path.line(*m, f=TRAVEL_FEED)
            path.line(*at(0, -B, su, sv))
            # half circles with radius B along the long side
            if A - B > 0.01:
                for k in range(arcs):
                    c = (k + 1) * step_arcs
                    path.line(*at(c - step_arcs, -B, su, sv), f=TRAVEL_FEED)
                    path.line(*at(c, -B, su, sv), f=feed)
                    path.arc(True, *at(c, B, su, sv), sv[0] * B, sv[1] * B, f=feed)
            # corners of this end, arcs with a radius from B down to r
            for k in range(corner_passes):
                R = B - (k + 1) * step_corner
                path.line(*at(A - R - step_corner, -B, su, sv), f=TRAVEL_FEED)
                path.line(*at(A - R, -B, su, sv), f=feed)
                path.arc(True, *at(A, -(B - R), su, sv), sv[0] * R, sv[1] * R, f=feed)
                path.line(*at(A, B - R, su, sv))
                path.arc(True, *at(A - R, B, su, sv), 0 - su[0] * R, 0 - su[1] * R)
        # the contour once at this depth, removes the ridges the arcs leave on the long walls
        path.line(*m, f=TRAVEL_FEED)
        path.line(*at(0, B), f=feed)
        contour(A, B, r)
        if i < passes_z - 1:
            path.line(z=z + Z_HOP, f=TRAVEL_FEED)
            path.line(*h1)
            path.line(z=z, f=feed)
    # finishing passes, the tool is at (0, B) of the roughing
    b_path = B
    for offset in finish_offsets(p):
        d = r_tool + offset
        if half_short - d != b_path:
            b_path = half_short - d
            path.line(*at(0, b_path), f=t.feed_finish)
        contour(half_long - d, b_path, r_corner - d, t.feed_finish)
    path.line(*m)
    path.line(z=save, f=TRAVEL_FEED)
    finish(path)


def polygon_geometry(corners, rotation):
    # (cos and sin of half the angle between two corners, direction of the first flat, directions of the corners)
    half = math.pi / corners
    t_cos, t_sin = math.cos(half), math.sin(half)
    b = (((rotation + 180) % 360) - 180) * math.pi / 180
    rot_cos, rot_sin = math.cos(b), math.sin(b)
    flat = (rot_cos * t_cos - rot_sin * t_sin, rot_sin * t_cos + rot_cos * t_sin)
    directions = [(math.cos(b + 2 * half * k), math.sin(b + 2 * half * k)) for k in range(corners)]
    return t_cos, flat, directions


def corner_engagement(r_from, r_to, half, r_tool):
    # largest engagement angle of the tool while it cuts a corner with a path radius of r_to, after the same corner was
    # cut with r_from. Both arcs touch the two flats, half: angle from the normal of a flat to the corner (radians)
    shift = (r_from - r_to) / math.cos(half) # between the centers of the arcs, towards the corner
    largest = 0
    for k in range(5): # from the start of the arc to its middle, afterwards it gets less
        angle = half * k / 4 # of the tool center on the new arc, from the normal of the flat
        x = shift * math.cos(half) + r_to * math.cos(angle)
        y = shift * math.sin(half) + r_to * math.sin(angle)
        distance = math.hypot(x, y) # from the center of the old arc
        if distance == 0:
            continue
        cos = ((r_from + r_tool) ** 2 - distance ** 2 - r_tool ** 2) / (2 * distance * r_tool)
        largest = max(largest, math.acos(min(max(cos, -1), 1)) + math.atan2(y, x) - angle)
    return largest


def corner_radii(r_start, r_end, half, step_xy, r_tool):
    # path radii that clear a corner from the arc r_start down to r_end, each as small as the engagement of a straight
    # cut with step_xy allows. The last bit goes in one thin cut: into a corner as small as the tool the angle can't stay
    allowed = math.acos(max(1 - step_xy / r_tool, -1))
    depth = 1 / math.cos(half) - 1 # cut into the corner per radius
    radii = []
    r = r_start
    while r - r_end > 1e-6:
        if (r - r_end) * depth <= step_xy / 4 or corner_engagement(r, r_end, half, r_tool) <= allowed:
            r = r_end
        else:
            low, high = r_end, r # too much, nothing to cut
            for _ in range(30):
                middle = (low + high) / 2
                if corner_engagement(r, middle, half, r_tool) <= allowed:
                    high = middle
                else:
                    low = middle
            r = max(min(high, r - step_xy / 10), r_end) # always goes on
        radii.append(r)
    return radii


def mill_polygon_pocket(path, p, t):
    x0, y0, corners, rotation = p["X_START"], p["Y_START"], int(p["CORNERS"]), p["ROTATION"]
    r_final, z0, stock_z, helix_ratio = p["WIDTH"] / 2, p["Z"], p["STOCK_Z"], p["HELIX_RATIO"]
    r_corner = p["CORNER_RADIUS"]
    allowance = finish_allowance(p, t.a)
    r_tool = t.r_tool
    half = math.pi / corners
    t_cos, _, directions = polygon_geometry(corners, rotation)
    normals = [polygon_geometry(corners, rotation + 360 * k / corners)[1] for k in range(corners)] # after corner k
    save = z_save(p)
    passes_z = ceil((stock_z + STARTING_DISTANCE) / t.step_z)
    step_z = (stock_z + STARTING_DISTANCE) / passes_z
    step_xy = min(t.a / min(step_z, stock_z), r_tool * 1.5)

    def path_radius(d):
        # corner radius of the tool path d inside the finished walls, 0: a sharp corner, the tool leaves its own radius
        r = min(r_corner, r_final) - r_tool - d
        return r if r > 0.01 else 0

    def tangent(r, radius, k, normal):
        # where the arc in corner k (path radius, flats of the path at r) touches the flat with this normal
        s = (r - radius) / t_cos
        return x0 + s * directions[k][0] + radius * normal[0], y0 + s * directions[k][1] + radius * normal[1]

    def corner_arc(r, radius, k, f = None):
        # along the flat before corner k to its arc and around it
        before = normals[k - 1]
        path.line(*tangent(r, radius, k, before), f=f)
        if radius > 0:
            path.arc(True, *tangent(r, radius, k, normals[k]), 0 - radius * before[0], 0 - radius * before[1])

    # the incircle first (roughed only, the finishing passes go around the polygon), the corners afterwards
    mill_circular_pocket(path, {"X_START": x0, "Y_START": y0, "DIAMETER": 2 * r_final, "Z": z0, "STOCK_Z": stock_z,
                                "HELIX_RATIO": helix_ratio, "FINISH_ALLOWANCE": allowance, "FINISH_PASSES": 0}, t)

    path.start(t.tool, t.rpm, save)
    path.line(x0, y0)
    path.line(z=save, f=TRAVEL_FEED)
    # every corner with arcs of a smaller and smaller radius, so the tool never runs straight into it. The way back to
    # the next arc is straight through the cleared area
    r = r_final - allowance - r_tool # from the center to the flats of the roughing path
    radii = corner_radii(r, path_radius(allowance), half, step_xy, r_tool)
    feed = t.feed / 1.5 # the outside of the tool path is faster on the arcs
    inside = max(r - 0.5, 0) # where the tool goes down, in the cleared incircle
    flat = normals[-1]
    for i in range(passes_z):
        z = z0 + (passes_z - 1 - i) * step_z
        path.line(x0 + inside * flat[0], y0 + inside * flat[1], f=TRAVEL_FEED)
        path.line(z=z, f=t.feed)
        for k in range(corners):
            previous = r
            for radius in radii:
                path.line(*tangent(r, previous, k, normals[k - 1]), f=TRAVEL_FEED)
                corner_arc(r, radius, k, feed)
                path.line(*tangent(r, previous, k, normals[k])) # to where the previous arc has cut
                previous = radius
    path.line(x0 + inside * flat[0], y0 + inside * flat[1], f=TRAVEL_FEED)
    for offset in finish_offsets(p):
        r = r_final - r_tool - offset
        path.line(x0 + r * flat[0], y0 + r * flat[1], f=t.feed_finish)
        for k in range(corners):
            corner_arc(r, path_radius(offset), k)
        path.line(x0 + r * flat[0], y0 + r * flat[1])
    path.line(x0 + inside * flat[0], y0 + inside * flat[1])
    path.line(z=save, f=TRAVEL_FEED)
    finish(path)
