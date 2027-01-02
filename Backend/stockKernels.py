"""
The inner loops of Backend/materialRemoval.py compiled with Numba: HeightMap.sweep and the checks of material_over for many
moves in one call. Only imported through materialRemoval.load_kernels(), the app works without Numba too.
They calculate in 32 bit in the same order as the numpy code there, so both give the same surface (exactly for flat tools,
within 1e-5 mm with a corner radius): a change to
HeightMap.cover, rounded, sweep or material_over needs the same change here. The machine code is cached in __pycache__.
"""
import math

import numpy as np
from numba import njit

UNDER_TOLERANCE = 1e-3 # mm, like in materialRemoval.py
CORNER_STEPS = 12 # like in materialRemoval.py, not imported: the cache only notices changes of this file

F = np.float32
HEIGHTS, LINE, POINTS = "float32[:, ::1]", "float32[::1]", "float64[:, ::1]"


@njit(cache=True, inline="always")
def first_at(line, value):
    # np.searchsorted
    low, high = 0, len(line)
    while low < high:
        middle = (low + high) // 2
        if line[middle] < value:
            low = middle + 1
        else:
            high = middle
    return low


@njit(cache=True, inline="always")
def rounded(height, distance, radius, corner):
    # height: that of the tip + corner
    outer = min(max(math.sqrt(distance) - F(radius - corner), F(0)), F(corner))
    return height - math.sqrt(max(F(corner * corner) - outer * outer, F(0)))


@njit(cache=True, inline="always")
def ramp_height(x, y, z0, dx, dy, dz, square, radius, corner, first):
    # height of the tip over a point next to a sloped move, x and y from its start (all 32 bit except radius, corner)
    along = (x * dx + y * dy) / square
    side = x * dy - y * dx
    reach = math.sqrt(max(F(radius * radius) - side * side / square, F(0)) / square)
    first_t, last_t = max(along - reach, F(0)), min(along + reach, F(1))
    if first:
        return z0 + dz * first_t
    if corner > 0:
        lowest = F(np.inf)
        for k in range(CORNER_STEPS + 1):
            t = first_t + (last_t - first_t) * F(k) / F(CORNER_STEPS)
            a, b = x - t * dx, y - t * dy
            lowest = min(lowest, rounded(z0 + dz * t + F(corner), a * a + b * b, radius, corner))
        return lowest
    return z0 + dz * (last_t if dz < 0 else first_t)


@njit(cache=True, inline="always")
def squared_distance(x, y, dx, dy, square, moves):
    # of a point from the path of the tool center
    if not moves:
        return x * x + y * y
    nearest = min(max((x * dx + y * dy) / square, F(0)), F(1))
    a, b = x - nearest * dx, y - nearest * dy
    return a * a + b * b


@njit(cache=True, inline="always")
def area(xs, ys, start, end, radius):
    return (first_at(ys, min(start[1], end[1]) - radius), first_at(ys, max(start[1], end[1]) + radius),
            first_at(xs, min(start[0], end[0]) - radius), first_at(xs, max(start[0], end[0]) + radius))


@njit(cache=True)
def sweep(heights, xs, ys, bottom, top, start, end, radius, corner, neck, cutter, taper):
    # HeightMap.sweep: (first row, row after the last, points looked at), rows 0, 0 if nothing was lowered
    z0, z1 = start[2], end[2]
    if min(z0, z1) >= top:
        return 0, 0, 0
    j0, j1, i0, i1 = area(xs, ys, start, end, radius)
    if i0 >= i1 or j0 >= j1:
        return 0, 0, 0
    low = max(min(z0, z1), bottom)
    dx, dy, dz = end[0] - start[0], end[1] - start[1], z1 - z0
    square = dx * dx + dy * dy
    moves = square >= 1e-12
    sloped = moves and abs(dz) >= 1e-9
    limit = F(radius * radius)
    under = neck < radius
    reach = F(max(z0, z1) + UNDER_TOLERANCE)
    low32, bottom32, dx32, dy32, square32 = F(low), F(bottom), F(dx), F(dy), F(square)
    rows0, rows1 = 0, 0
    for j in range(j0, j1):
        row = heights[j, i0:i1]
        highest = F(-np.inf)
        for i in range(len(row)):
            highest = max(highest, row[i])
        if highest <= low32:
            continue # nothing left in this row
        y = ys[j] - F(start[1])
        lowered = 0
        if not sloped and corner <= 0 and not under:
            for i in range(len(row)):
                distance = squared_distance(xs[i0 + i] - F(start[0]), y, dx32, dy32, square32, moves)
                old = row[i]
                new = low32 if distance <= limit and low32 < old else old
                lowered += new != old
                row[i] = new
        else:
            for i in range(len(row)):
                if row[i] <= low32:
                    continue
                x = xs[i0 + i] - F(start[0])
                distance = squared_distance(x, y, dx32, dy32, square32, moves)
                if distance > limit:
                    continue
                if under and distance > F(neck * neck):
                    # beside the neck only what the cutting edges reach, material above them stays
                    edge = F(cutter)
                    if taper > 0:
                        edge = min(edge, (F(radius) - math.sqrt(distance)) / F(taper))
                    if row[i] > reach + edge:
                        continue
                if sloped:
                    height = ramp_height(x, y, F(z0), dx32, dy32, F(dz), square32, radius, corner, False)
                else:
                    height = rounded(F(low + corner), distance, radius, corner)
                height = max(height, bottom32)
                if height < row[i]:
                    row[i] = height
                    lowered += 1
        if lowered:
            if rows1 == 0:
                rows0 = j
            rows1 = j + 1
    return rows0, rows1, (j1 - j0) * (i1 - i0)


@njit(cache=True)
def material_over(heights, xs, ys, bottom, top, start, end, radius, corner, lift, first, enter, leave):
    # whether HeightMap.material_over finds any
    z0, z1 = start[2], end[2]
    if min(z0, z1) + lift >= top:
        return False
    j0, j1, i0, i1 = area(xs, ys, start, end, radius)
    if i0 >= i1 or j0 >= j1:
        return False
    low = max(min(z0, z1), bottom)
    none_left = F(low + lift)
    dx, dy, dz = end[0] - start[0], end[1] - start[1], z1 - z0
    square = dx * dx + dy * dy
    moves = square >= 1e-12
    sloped = moves and abs(dz) >= 1e-9
    limit = F(radius * radius)
    dx32, dy32, square32 = F(dx), F(dy), F(square)
    level = z0 if first and not moves else low
    for j in range(j0, j1):
        row = heights[j, i0:i1]
        highest = F(-np.inf)
        for i in range(len(row)):
            highest = max(highest, row[i])
        if highest <= none_left:
            continue
        y = ys[j] - F(start[1])
        for i in range(len(row)):
            if row[i] <= none_left:
                continue
            x = xs[i0 + i] - F(start[0])
            distance = squared_distance(x, y, dx32, dy32, square32, moves)
            if distance > limit:
                continue
            if sloped:
                height = np.float64(ramp_height(x, y, F(z0), dx32, dy32, F(dz), square32, radius, corner, first))
            elif corner > 0 and not first:
                height = np.float64(rounded(F(level + corner), distance, radius, corner))
            else:
                height = level
            if min(np.float64(row[i]), leave[j, i0 + i]) > max(height + lift, enter[j, i0 + i]):
                return True
    return False


@njit(f"Tuple((int64, int64, int64))({HEIGHTS}, {LINE}, {LINE}, float64, float64, {POINTS}, {POINTS}, int64, int64, "
      "float64, float64, float64, float64, float64, int64)", cache=True)
def sweep_moves(heights, xs, ys, bottom, top, starts, ends, first, last, radius, corner, neck, cutter, taper, most):
    # cuts the moves first to last - 1, or fewer once most points were looked at: (the next move, rows changed)
    rows0, rows1, looked = 0, 0, 0
    for index in range(first, last):
        j0, j1, count = sweep(heights, xs, ys, bottom, top, starts[index], ends[index], radius, corner, neck,
                              cutter, taper)
        if j1:
            rows0, rows1 = (min(rows0, j0), max(rows1, j1)) if rows1 else (j0, j1)
        looked += count + 50 # a move beside the stock isn't free
        if looked >= most:
            return index + 1, rows0, rows1
    return last, rows0, rows1


@njit(f"int64({HEIGHTS}, {LINE}, {LINE}, float64, float64, {POINTS}, {POINTS}, boolean[::1], int64, int64, float64, float64, "
      f"boolean, float64, float64, float64, float64, float64, {POINTS}, {POINTS}, boolean, int8[::1])", cache=True)
def check_moves(heights, xs, ys, bottom, top, starts, ends, travel, first, last, radius, corner, has_shank, shank, cutter,
                taper, edge, tolerance, enter, leave, stop, found):
    # the loop of collisions.tool_collisions for one run: checks each move, then cuts it. found[move]: 1 a travel move
    # into the material, 2 the shank touches it, 0 none. stop: ends before cutting the first move where something was
    # found. Returns the next move
    for index in range(first, last):
        start, end = starts[index], ends[index]
        if travel[index] and material_over(heights, xs, ys, bottom, top, start, end, radius - edge, corner, tolerance, False,
                                           enter, leave):
            found[index] = 1
        elif has_shank and material_over(heights, xs, ys, bottom, top, start, end, shank - edge, 0.0, cutter + tolerance,
                                         True, enter, leave):
            found[index] = 2
        if stop and found[index]:
            return index
        sweep(heights, xs, ys, bottom, top, start, end, radius, corner, shank, cutter, taper)
    return last
