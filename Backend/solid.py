from collections import namedtuple

import numpy as np
from manifold3d import CrossSection, FillRule, Manifold, OpType

from Backend.stock import CYLINDER_SIDES


# triangles of the part after carving: vertices (n, 3), triangles (m, 3) and per triangle the index of the cut that
# made its surface, -1 for the untouched surface of the stock, and the index of its frame in Cut.frames()
SolidMesh = namedtuple("SolidMesh", ["vertices", "triangles", "cut", "copy"])

ABOVE_STOCK = 1 # how far a cut reaches past the stock towards the tool
MIN_AIR = 0.01 # mean thickness of a piece in the air, thinner ones are only rounding between shapes that touch
CUTTER_SIDES = 64 # of the cutter in an undercut
MIN_HEIGHT = 0.01 # height of the outline of a cut without stock in Z, a solid needs some
# from part coordinates to (x, z, -y): projecting along the last axis gives the view of the XZ scene
XZ_VIEW = [[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0]]


def prism(shape, floor, height, frame):
    # the solid of a shape from the floor upwards along the tool, in part coordinates, one Manifold per piece
    solids = []
    for piece in shape.pieces():
        polygons = piece.outline()
        if polygons and all(np.isfinite(polygon).all() for polygon in polygons):
            area = CrossSection(polygons, fillrule=FillRule.EvenOdd)
            solid = Manifold.extrude(area, height).translate((0, 0, floor))
            plane = piece.floor_plane() if hasattr(piece, "floor_plane") else None
            if plane is not None:
                solid = solid.trim_by_plane(tuple(plane[0].tolist()), float(plane[1])) # a sloped floor
            if not solid.is_empty():
                solids.append(solid.transform(frame.matrix()))
    return solids


def cut_solids(cut, height, frame):
    # the solids a cut removes in one frame: prism(), or only the way of the cutter itself under other material
    if not cut.undercut:
        return prism(cut.shape, cut.z, height, frame)
    solids = []
    for lines, ((low, r_low), (high, r_high)) in cut.undercut:
        cutter = Manifold.cylinder(high - low, r_low, r_high, circular_segments=CUTTER_SIDES)
        for line in lines:
            placed = [cutter.translate((float(x), float(y), cut.z + low)) for x, y in line]
            solids += [Manifold.batch_hull([a, b]) for a, b in zip(placed, placed[1:])]
    return [Manifold.batch_boolean(solids, OpType.Add).transform(frame.matrix())] if solids else []


def stock_corners(stock):
    return np.array([(x, y, z) for x in (stock.x_min, stock.x_min + stock.x_size)
                     for y in (stock.y_min, stock.y_min + stock.y_size) for z in (stock.z_bottom, stock.z_top)], dtype=float)


def stock_solid(stock):
    # the Manifold of the raw material
    low, high = stock.low(), stock.high()
    if stock.axis() is None:
        return Manifold.cube(tuple((high - low).tolist())).translate(tuple(low.tolist()))
    axis, (a, b), center, radii = stock.ellipse()
    # a unit cylinder along Z from 0 to 1, its X to a, Y to b and Z to the axis (right handed, no mirror)
    matrix = np.zeros((3, 4))
    matrix[a, 0], matrix[b, 1], matrix[axis, 2] = radii[0], radii[1], high[axis] - low[axis]
    matrix[a, 3], matrix[b, 3], matrix[axis, 3] = center[0], center[1], low[axis]
    return Manifold.cylinder(1.0, 1.0, circular_segments=CYLINDER_SIDES).transform(matrix.tolist())


def carve(stock, cuts, active_index):
    # SolidMesh of the block after the cuts up to active_index (cuts: one Cut or None per cycle).
    # A cut removes everything from its floor towards the tool, as far as the block reaches
    block = stock_solid(stock).as_original()
    solids = [block]
    source = {block.original_id(): (-1, 0)} # id of a solid: index of its cut and of the frame
    corners = stock_corners(stock)
    for index, cut in enumerate(cuts[:active_index + 1]):
        if cut is None:
            continue
        for number, frame in enumerate(cut.frames()):
            height = frame.to_program(corners)[:, 2].max() + ABOVE_STOCK - cut.z
            if height <= 0:
                continue # above the whole stock, it removes nothing
            for solid in cut_solids(cut, height, frame):
                solid = solid.as_original()
                source[solid.original_id()] = index, number
                solids.append(solid)

    mesh = Manifold.batch_boolean(solids, OpType.Subtract).to_mesh()
    cut = np.full(len(mesh.tri_verts), -1)
    number = np.zeros(len(mesh.tri_verts), dtype=int)
    # a run is a range of triangles that come from the same solid, run_index counts their corners
    for first, last, original in zip(mesh.run_index[:-1], mesh.run_index[1:], mesh.run_original_id):
        cut[first // 3:last // 3], number[first // 3:last // 3] = source.get(original, (-1, 0))
    return SolidMesh(mesh.vert_properties[:, :3], mesh.tri_verts, cut, number)


def finished_solid(cut, frame, stock):
    # the Manifold a cut removes in one frame, from its floor out past the stock, None if it removes nothing
    height = frame.to_program(stock_corners(stock))[:, 2].max() + ABOVE_STOCK - cut.z
    solids = cut_solids(cut, height, frame) if height > 0 else []
    return Manifold.batch_boolean(solids, OpType.Add) if solids else None


def in_air(stock, cuts, rows):
    # what the cuts of these rows cover (from the floor to the top of their material) where nothing is left to mill:
    # beside or above the block, or where a cut before them was. Triangles (n, 3, 3) and per triangle the row
    part = stock_solid(stock)
    triangles, source = [np.empty((0, 3, 3))], [np.empty(0, dtype=int)]
    rows = {row for row in rows if 0 <= row < len(cuts) and cuts[row] is not None}
    for row, cut in enumerate(cuts[:max(rows, default=-1) + 1]):
        if cut is None:
            continue
        if row in rows:
            solids = [solid for frame in cut.frames()
                      for solid in cut_solids(cut, max(cut.top - cut.z, MIN_HEIGHT), frame)]
            for piece in (Manifold.batch_boolean(solids, OpType.Add) - part).decompose() if solids else []:
                if 2 * piece.volume() > MIN_AIR * piece.surface_area():
                    mesh = piece.to_mesh()
                    triangles.append(mesh.vert_properties[:, :3][mesh.tri_verts])
                    source.append(np.full(len(mesh.tri_verts), row))
        removed = [solid for solid in (finished_solid(cut, frame, stock) for frame in cut.frames()) if solid is not None]
        part = Manifold.batch_boolean([part, *removed], OpType.Subtract)
    return np.concatenate(triangles), np.concatenate(source)


def inside_cut(points, cut, frame):
    # which points (n, 3) of the part lie in what a cut removes in one frame (from its floor out along the tool)
    local = frame.to_program(np.asarray(points, dtype=float))
    inside = np.zeros(len(local), dtype=bool)
    for piece in cut.shape.pieces():
        polygons = piece.outline()
        if not polygons:
            continue
        crossings = np.zeros(len(local), dtype=bool)
        x, y = local[:, 0, None], local[:, 1, None]
        for polygon in polygons: # even-odd, a polygon inside another one is a hole
            polygon = np.asarray(polygon, dtype=float)
            x1, y1 = polygon[:, 0], polygon[:, 1]
            x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
            spans = (y1 > y) != (y2 > y)
            with np.errstate(divide="ignore", invalid="ignore"):
                meet = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            crossings ^= (np.count_nonzero(spans & (x < meet), axis=1) % 2).astype(bool)
        above = local[:, 2] >= cut.z
        plane = piece.floor_plane() if hasattr(piece, "floor_plane") else None
        if plane is not None:
            above &= local @ plane[0] >= plane[1] # a sloped floor, like trim_by_plane in prism
        inside |= crossings & above
    return inside


def stock_silhouette(stock, view, frame):
    # polygons of the raw material like silhouette(), seen in the program coordinates of a frame
    inverse = np.column_stack((frame.rotation.T, -frame.rotation.T @ frame.point))
    solid = stock_solid(stock).transform(inverse)
    if view == "xz":
        solid = solid.transform(XZ_VIEW)
    return solid.project().to_polygons()


def silhouette(cut, view, frame):
    # polygons of the area a cut covers in one of its frames, from its floor to the top of its material, seen along Z ("xy") or Y ("xz").
    # In coordinates of the view (x, y) or (x, z), a polygon inside another one is a hole
    solids = cut_solids(cut, max(cut.top - cut.z, MIN_HEIGHT), frame)
    if not solids:
        return []
    solid = Manifold.batch_boolean(solids, OpType.Add)
    if view == "xz":
        solid = solid.transform(XZ_VIEW)
    return solid.project().to_polygons()
