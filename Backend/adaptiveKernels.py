"""
Adaptive clearing of a pocket, compiled with Numba (Backend/adaptiveClearing.py uses it): the tool advances in small steps
and turns as far into the material as the allowed engagement and the walls let it, so its load stays the same.

The cleared area is a grid with the distance of each point to the way of the tool center (cleared up to the tool radius).
It is smooth, so between the grid points it is known much finer than the grid. A second grid has the distance of the tool
center to the walls (negative: not allowed there). Angles in radians, the material lies on the right of the tool (climb).
"""
import math

import numpy as np
from numba import njit

ANGLES = 144 # points around the tool where the material is looked up
SIDES = 16 # directions in which next_start looks for material
FIRST_TURN = 1.2 # into the material at the start of a pass
TURN = 0.3 # a step that turns more than this is made shorter
WIDER = 1.4 # on an inside curve the same material lies on a larger angle, up to this much of the target
WASTE = 0.6 # a pass along a wall that removes less of what it could is left to the lap along the wall
OK, TOO_LONG = 0, 1
HELIX, PASS = 0, 1 # what a part of the path is

GRID = "float32[:, ::1]"


@njit("void(float32[:, ::1], float64, float64, float64, float64, float64[:, ::1])", cache=True)
def wall_distances(result, x0, y0, h, band, segments):
    # lowers result to the distance to the lines and arcs, up to band away from them. Rows x1, y1, x2, y2, cx, cy,
    # radius (0: line), ccw (1, -1), sweep
    for k in range(len(segments)):
        ax, ay, bx, by, cx, cy, radius, ccw, sweep = segments[k]
        dx, dy = bx - ax, by - ay
        square = max(dx * dx + dy * dy, 1e-18)
        mx, my = 0.0, 0.0
        if radius > 0: # direction of the middle of the arc, a point is beside it within half its sweep
            middle = math.atan2(ay - cy, ax - cx) + ccw * sweep / 2
            mx, my = math.cos(middle), math.sin(middle)
        limit = math.cos(min(sweep / 2, math.pi))
        # an arc lies within its chord plus its height, at most the diameter
        more = band + (min(radius * (1 - math.cos(min(sweep / 2, math.pi))), 2 * radius) if radius > 0 else 0.0)
        i0, i1 = max(int((min(ax, bx) - more - x0) / h), 0), min(int((max(ax, bx) + more - x0) / h) + 2, result.shape[1])
        j0, j1 = max(int((min(ay, by) - more - y0) / h), 0), min(int((max(ay, by) + more - y0) / h) + 2, result.shape[0])
        for j in range(j0, j1):
            y = y0 + j * h
            for i in range(i0, i1):
                x = x0 + i * h
                if radius > 0:
                    px, py = x - cx, y - cy
                    length = math.sqrt(px * px + py * py)
                    if px * mx + py * my >= limit * length:
                        distance = abs(length - radius)
                    else:
                        distance = math.sqrt(min((x - ax) ** 2 + (y - ay) ** 2, (x - bx) ** 2 + (y - by) ** 2))
                else:
                    part = min(max(((x - ax) * dx + (y - ay) * dy) / square, 0.0), 1.0)
                    distance = math.sqrt((ax + part * dx - x) ** 2 + (ay + part * dy - y) ** 2)
                if distance < result[j, i]:
                    result[j, i] = distance


@njit("void(float32[:, ::1], float64)", cache=True)
def spread(result, h):
    # further away than the band of wall_distances: about the distance (up to 8 % too large), from point to point
    ny, nx = result.shape
    d = h * math.sqrt(2)
    for j in range(ny):
        for i in range(nx):
            best = result[j, i]
            if i:
                best = min(best, result[j, i - 1] + h)
            if j:
                best = min(best, result[j - 1, i] + h)
                if i:
                    best = min(best, result[j - 1, i - 1] + d)
                if i + 1 < nx:
                    best = min(best, result[j - 1, i + 1] + d)
            result[j, i] = best
    for j in range(ny - 1, -1, -1):
        for i in range(nx - 1, -1, -1):
            best = result[j, i]
            if i + 1 < nx:
                best = min(best, result[j, i + 1] + h)
            if j + 1 < ny:
                best = min(best, result[j + 1, i] + h)
                if i:
                    best = min(best, result[j + 1, i - 1] + d)
                if i + 1 < nx:
                    best = min(best, result[j + 1, i + 1] + d)
            result[j, i] = best


@njit("void(boolean[:, ::1], float64, float64, float64, float64[:, ::1], boolean)", cache=True)
def fill(inside, x0, y0, h, polygon, value):
    # sets the grid points in a polygon (rows x, y, even-odd) to value
    count = len(polygon)
    found = np.empty(count)
    for j in range(inside.shape[0]):
        y = y0 + j * h
        n = 0
        for k in range(count):
            ax, ay = polygon[k]
            bx, by = polygon[(k + 1) % count]
            if (ay > y) != (by > y):
                found[n] = ax + (y - ay) * (bx - ax) / (by - ay)
                n += 1
        row = np.sort(found[:n])
        for k in range(0, n - 1, 2):
            i0 = max(int(math.ceil((row[k] - x0) / h)), 0)
            i1 = min(int(math.floor((row[k + 1] - x0) / h)) + 1, inside.shape[1])
            for i in range(i0, i1):
                inside[j, i] = value


@njit(cache=True, inline="always")
def at(grid, x0, y0, h, x, y, outside):
    # the value between the grid points
    u, v = (x - x0) / h, (y - y0) / h
    i, j = int(math.floor(u)), int(math.floor(v))
    if i < 0 or j < 0 or i + 1 >= grid.shape[1] or j + 1 >= grid.shape[0]:
        return outside
    u -= i
    v -= j
    return ((1 - v) * ((1 - u) * grid[j, i] + u * grid[j, i + 1])
            + v * ((1 - u) * grid[j + 1, i] + u * grid[j + 1, i + 1]))


@njit(cache=True)
def engagement(way, x0, y0, h, r, x, y, heading, whole, circle):
    # (engaged angle, material removed per mm of travel along the heading). whole: also behind the tool
    count = ANGLES if whole else ANGLES * 5 // 8
    first = 0 if whole else int(round((heading / (2 * math.pi) * ANGLES))) - count // 2
    hx, hy = math.cos(heading), math.sin(heading)
    total, removed = 0.0, 0.0
    width = 2 * math.pi / ANGLES
    # between the grid points the distance comes out up to h * h / (8 * r) too large: not material
    edge = r + 0.2 * h * h / r + 0.0002
    before = 0.0
    for k in range(count + 1):
        c, s = circle[(first + k) % ANGLES]
        over = at(way, x0, y0, h, x + r * c, y + r * s, 0.0) - edge # > 0: material
        if k:
            if over > 0 and before > 0:
                part = 1.0
            elif over > 0 or before > 0:
                part = max(over, before) / (max(over, before) - min(over, before))
            else:
                part = 0.0
            if part > 0:
                total += part * width
                removed += part * width * r * max(c * hx + s * hy, 0.0)
        before = over
    return total, removed


@njit(cache=True)
def cut(way, x0, y0, h, r, ax, ay, bx, by):
    # the tool center moves straight from a to b. Returns whether something may have been left there: also what is too
    # thin for the points of engagement()
    left = np.float32(r - 0.7 * h)
    touched = False
    reach = r + 2.5 * h
    i0, i1 = max(int((min(ax, bx) - reach - x0) / h), 0), min(int((max(ax, bx) + reach - x0) / h) + 2, way.shape[1])
    j0, j1 = max(int((min(ay, by) - reach - y0) / h), 0), min(int((max(ay, by) + reach - y0) / h) + 2, way.shape[0])
    dx, dy = np.float32(bx - ax), np.float32(by - ay)
    square = max(dx * dx + dy * dy, np.float32(1e-12))
    for j in range(j0, j1):
        y = np.float32(y0 + j * h - ay)
        row = way[j, i0:i1]
        start = np.float32(x0 + i0 * h - ax)
        for i in range(len(row)):
            x = start + np.float32(i) * np.float32(h)
            part = min(max((x * dx + y * dy) / square, np.float32(0)), np.float32(1))
            a, b = x - part * dx, y - part * dy
            distance = math.sqrt(a * a + b * b)
            if distance < row[i]:
                touched |= row[i] > left and distance <= left
                row[i] = distance
    return touched


@njit(cache=True)
def free_way(way, walls, x0, y0, h, r, ax, ay, bx, by, circle):
    # whether the tool can go straight from a to b through what is already cleared
    length = math.hypot(bx - ax, by - ay)
    count = int(length / (0.15 * r)) + 1
    least = -0.006 - 0.25 * h * h / r # as close as the lap along the wall
    for k in range(count + 1):
        x, y = ax + (bx - ax) * k / count, ay + (by - ay) * k / count
        if at(walls, x0, y0, h, x, y, -1.0) < least:
            return False
        for n in range(ANGLES):
            if at(way, x0, y0, h, x + r * circle[n, 0], y + r * circle[n, 1], 0.0) > r + 0.004:
                return False
    return True


@njit(cache=True)
def run_pass(way, walls, x0, y0, h, r, target, step, least, x, y, heading, points, n, circle):
    # steps until there is nothing to cut any more: (number of points, removed area). The start is a point too
    points[n, 0], points[n, 1] = x, y
    n += 1
    first = n
    last_cut = n
    s, turning = least * 2, 0.0 # turning: per mm
    most = r * (1 - math.cos(target)) # removed per mm: what counts, the angle is only kept within limits
    widest = WIDER * target
    idle, removed = 0.0, 0.0
    while n < len(points):
        # turns into the material at most like this. At the start at once: a wide curve there would lead away from the wall
        # and leave ridges of material standing at it
        right = -4.0 * s / r if n > first else -FIRST_TURN
        guess = min(max(turning * s, right), 0.5)

        good, bad, found = 0.0, 0.0, False
        wide = max(0.04, 0.3 * abs(guess))
        angle = guess
        load = 0.0
        for _ in range(12):
            a = heading + angle
            px, py = x + s * math.cos(a), y + s * math.sin(a)
            fits = at(walls, x0, y0, h, px, py, -1.0) >= 0
            if fits:
                value, area = engagement(way, x0, y0, h, r, px, py, a, False, circle)
                fits = value <= widest and area <= most
            if fits:
                good, load, found = angle, value, True
                if angle == guess or angle < guess: # further to the right
                    if angle <= right:
                        bad = angle
                        break
                    if angle < guess and bad > 0.5:
                        break
                    angle = max(angle - wide, right)
                    wide *= 2
                else:
                    break
            else:
                if found: # the limit lies between the last one that fits and this one
                    bad = angle
                    break
                bad = angle
                angle += wide
                wide *= 2
                if angle > 3.0:
                    break
        if not found:
            if s > least:
                s = max(s / 2, least)
                continue
            break
        if good > right:
            low, high = bad, good # low doesn't fit
            for _ in range(7):
                a = (low + high) / 2
                px, py = x + s * math.cos(heading + a), y + s * math.sin(heading + a)
                fits = at(walls, x0, y0, h, px, py, -1.0) >= 0
                if fits:
                    value, area = engagement(way, x0, y0, h, r, px, py, heading + a, False, circle)
                    fits = value <= widest and area <= most
                if fits:
                    high, load = a, value
                else:
                    low = a
            good = high
        if abs(good) > TURN and s > least and n > first:
            s = max(s / 2, least)
            continue
        heading += good
        turning = good / s
        px, py = x + s * math.cos(heading), y + s * math.sin(heading)
        removed += s * engagement(way, x0, y0, h, r, px, py, heading, False, circle)[1]
        touched = cut(way, x0, y0, h, r, x, y, px, py)
        x, y = px, py
        points[n, 0], points[n, 1] = x, y
        n += 1
        if load > 0.15 * target:
            idle = 0.0
        else:
            idle += s
        if load > 0 or touched:
            last_cut = n
        if idle > r:
            break
        if abs(good) < TURN / 2:
            s = min(s * 1.4, step)
    return max(last_cut, first), removed


@njit(cache=True)
def material_beside(way, walls, x0, y0, h, r, aside, x, y, circle):
    # (whether there is material the tool can cut from a point it has been at, heading with it on the right)
    best, heading = math.acos(1 - aside / r), 0.0
    for k in range(SIDES):
        a = 2 * math.pi * k / SIDES
        px, py = x + aside * math.cos(a), y + aside * math.sin(a)
        if at(walls, x0, y0, h, px, py, -1.0) < 0:
            continue
        angle = engagement(way, x0, y0, h, r, px, py, a, False, circle)[0]
        if angle > best:
            best, heading = angle + 0.02, a + math.pi / 2
    return best > math.acos(1 - aside / r), heading


@njit(cache=True)
def cut_tips(way, walls, x0, y0, h, r, step, points, n, parts, count, circle):
    # small tips between the passes, too thin for one of their own: straight over them from the closest point of the way
    # a tip can lie between the grid points; everywhere else the passes went by much closer
    edge = r - 0.7 * h
    ways = n
    if n == 0:
        return OK, n, count
    for j in range(walls.shape[0]):
        for i in range(walls.shape[1]):
            if walls[j, i] < 0.8 * r or way[j, i] <= edge: # the lap along the wall reaches those next to it
                continue
            tx, ty = x0 + i * h, y0 + j * h
            best, near = 1e18, 0
            for k in range(ways):
                square = (points[k, 0] - tx) ** 2 + (points[k, 1] - ty) ** 2
                if square < best:
                    best, near = square, k
            x, y = points[near]
            length = math.sqrt(best)
            dx, dy = (tx - x) / length, (ty - y) / length
            if n + int(length / step) + 3 > len(points) or count + 1 > len(parts):
                return TOO_LONG, n, count
            straight = free_way(way, walls, x0, y0, h, r, points[n - 1, 0], points[n - 1, 1], x, y, circle)
            first = n
            points[n, 0], points[n, 1] = x, y
            n += 1
            gone, clear_for = 0.0, 0.0
            while gone < length and clear_for < 0.3 * r:
                s = min(step, length - gone)
                px, py = x + s * dx, y + s * dy
                if at(walls, x0, y0, h, px, py, -1.0) < 0:
                    break
                gone += s
                way_there = engagement(way, x0, y0, h, r, px, py, math.atan2(dy, dx), False, circle)[1]
                clear_for = 0.0 if way_there > 1e-3 * r or way[j, i] > edge else clear_for + s
                cut(way, x0, y0, h, r, x, y, px, py)
                x, y = px, py
                points[n, 0], points[n, 1] = x, y
                n += 1
            if n - first > 1:
                parts[count] = PASS, first, n, 1 if straight else 0
                count += 1
            else:
                n = first
    return OK, n, count


@njit(f"Tuple((int64, int64, int64))({GRID}, {GRID}, float64, float64, float64, float64, float64, float64, float64, "
      "float64, float64, float64, float64[:, ::1], float64[:, ::1])", cache=True)
def clear(way, walls, x0, y0, h, r, target, aside, step, helix, least_helix, least_area, points, parts):
    """
    Clears everything that can be reached with the target engagement. points: the way of the tool center, parts: rows
    kind, first point, point after the last, whether the tool can go straight to it through the cleared area. A HELIX
    has one lap of points. Returns (status, points, parts)
    """
    circle = np.empty((ANGLES, 2))
    for k in range(ANGLES):
        circle[k, 0], circle[k, 1] = math.cos(2 * math.pi * k / ANGLES), math.sin(2 * math.pi * k / ANGLES)
    least = 0.03 * r
    n, count = 0, 0
    waiting = np.empty((len(parts), 2), dtype=np.int64) # parts that may have material beside them: next point, the end
    depth = 0
    while True:
        # a new entry in the widest solid place
        widest, bi, bj = least_helix, -1, -1
        for j in range(walls.shape[0]):
            for i in range(walls.shape[1]):
                if walls[j, i] > widest and way[j, i] >= r:
                    widest, bi, bj = walls[j, i], i, j
        if bi < 0:
            return cut_tips(way, walls, x0, y0, h, r, step, points, n, parts, count, circle)
        cx, cy, radius = x0 + bi * h, y0 + bj * h, min(helix, widest * 0.98)
        if n + 100 > len(points) or count + 2 > len(parts):
            return TOO_LONG, n, count
        first = n
        for k in range(65):
            a = 2 * math.pi * k / 64
            points[n, 0], points[n, 1] = cx + radius * math.cos(a), cy + radius * math.sin(a)
            if k:
                cut(way, x0, y0, h, r, points[n - 1, 0], points[n - 1, 1], points[n, 0], points[n, 1])
            n += 1
        parts[count] = HELIX, first, n, 0
        count += 1
        waiting[0] = first, n
        depth = 1
        while depth:
            k, end = waiting[depth - 1]
            if k >= end:
                depth -= 1
                continue
            x, y = points[k]
            there, heading = material_beside(way, walls, x0, y0, h, r, aside, x, y, circle)
            if not there:
                waiting[depth - 1, 0] += 1
                continue
            if count + 1 > len(parts):
                return TOO_LONG, n, count
            straight = free_way(way, walls, x0, y0, h, r, points[n - 1, 0], points[n - 1, 1], x, y, circle)
            i0, j0 = max(int((x - x0 - 6 * r) / h), 0), max(int((y - y0 - 6 * r) / h), 0)
            around = way[j0:j0 + int(12 * r / h), i0:i0 + int(12 * r / h)]
            before = around.copy()
            stop, removed = run_pass(way, walls, x0, y0, h, r, target, step, least, x, y, heading, points, n, circle)
            if stop >= len(points):
                return TOO_LONG, n, count
            length, room = 0.0, 0.0
            for i in range(n + 1, stop):
                length += math.hypot(points[i, 0] - points[i - 1, 0], points[i, 1] - points[i - 1, 1])
                room = max(room, at(walls, x0, y0, h, points[i, 0], points[i, 1], 0.0))
            if removed < least_area or room < 0.5 * r and removed < WASTE * length * r * (1 - math.cos(target)):
                # it can't get on from here: as if it hadn't been tried (unless it went further than what was kept)
                waiting[depth - 1, 0] += 1 if room >= 0.5 * r else 5
                far = 0.0
                for i in range(n, stop):
                    far = max(far, abs(points[i, 0] - x), abs(points[i, 1] - y))
                if far < 4.5 * r:
                    around[:] = before
                    continue
            parts[count] = PASS, n, stop, 1 if straight else 0
            count += 1
            waiting[depth] = n, stop
            depth += 1
            n = stop


@njit(f"void({GRID}, float64, float64, float64, float64, float64[:, ::1], float64[::1])", cache=True)
def follow(way, x0, y0, h, r, points, removed):
    # the material removed per mm along a given way, which is cleared then
    circle = np.empty((ANGLES, 2))
    for k in range(ANGLES):
        circle[k, 0], circle[k, 1] = math.cos(2 * math.pi * k / ANGLES), math.sin(2 * math.pi * k / ANGLES)
    for k in range(1, len(points)):
        (ax, ay), (bx, by) = points[k - 1], points[k]
        removed[k] = engagement(way, x0, y0, h, r, bx, by, math.atan2(by - ay, bx - ax), False, circle)[1]
        cut(way, x0, y0, h, r, ax, ay, bx, by)


@njit(f"boolean({GRID}, {GRID}, float64, float64, float64, float64, float64, float64, float64, float64)", cache=True)
def is_free(way, walls, x0, y0, h, r, ax, ay, bx, by):
    # free_way for the caller in Python
    circle = np.empty((ANGLES, 2))
    for k in range(ANGLES):
        circle[k, 0], circle[k, 1] = math.cos(2 * math.pi * k / ANGLES), math.sin(2 * math.pi * k / ANGLES)
    return free_way(way, walls, x0, y0, h, r, ax, ay, bx, by, circle)


@njit(cache=True)
def circle_through(a, b, c):
    # (x, y, radius) of the circle through three points, radius 0: they lie on a line
    ux, uy, vx, vy = b[0] - a[0], b[1] - a[1], c[0] - a[0], c[1] - a[1]
    d = 2 * (ux * vy - uy * vx)
    uu, vv = ux * ux + uy * uy, vx * vx + vy * vy
    if abs(d) < 1e-9 * (uu + vv) or vv == 0:
        return 0.0, 0.0, 0.0
    x, y = (vy * uu - uy * vv) / d, (ux * vv - vx * uu) / d
    return a[0] + x, a[1] + y, math.hypot(x, y)


@njit(cache=True)
def fits(points, i, j, tolerance):
    # (whether one line or arc follows the points i to j, its circle), radius 0: a line
    a, c = points[i], points[j]
    x, y, radius = circle_through(a, points[(i + j) // 2], c)
    if radius == 0 or radius > 2000:
        dx, dy = c[0] - a[0], c[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 1e-9:
            return j == i + 1, 0.0, 0.0, 0.0
        for k in range(i + 1, j):
            if abs((points[k, 0] - a[0]) * dy - (points[k, 1] - a[1]) * dx) > tolerance * length:
                return False, 0.0, 0.0, 0.0
        return True, 0.0, 0.0, 0.0
    turned = 0.0
    for k in range(i, j):
        p, q = points[k], points[k + 1]
        if abs(math.hypot(q[0] - x, q[1] - y) - radius) > tolerance:
            return False, 0.0, 0.0, 0.0
        turned += math.atan2((p[0] - x) * (q[1] - y) - (p[1] - y) * (q[0] - x), (p[0] - x) * (q[0] - x) + (p[1] - y) * (q[1] - y))
        if abs(turned) > 5.0:
            return False, 0.0, 0.0, 0.0
    return True, x, y, math.copysign(radius, turned)


@njit("int64(float64[:, ::1], int64, int64, float64, float64[:, ::1])", cache=True)
def simplify(points, first, last, tolerance, result):
    # the points first to last - 1 as lines and arcs: rows x, y (end), cx, cy, radius (0: line, negative: clockwise)
    count = 0
    i = first
    while i < last - 1:
        good, more = 1, 2
        while i + more < last and fits(points, i, i + more, tolerance)[0]:
            good, more = more, more * 2
        low, high = good, min(more, last - i)
        while high - low > 1:
            middle = (low + high) // 2
            if fits(points, i, i + middle, tolerance)[0]:
                low = middle
            else:
                high = middle
        _, x, y, radius = fits(points, i, i + low, tolerance)
        i += low
        result[count] = points[i, 0], points[i, 1], x, y, radius
        count += 1
    return count
