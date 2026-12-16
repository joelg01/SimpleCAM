import os
import re

import numpy as np

from Backend.i18n import tr

HEADER = 84 # bytes of a binary STL before the triangles: 80 of text, 4 for their number
TRIANGLE = np.dtype([("normal", "<f4", 3), ("corners", "<f4", (3, 3)), ("attribute", "<u2")])
VERTEX = re.compile(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", re.IGNORECASE)


class StlError(Exception):
    """The file can't be read as an STL, the text says why"""


def read_stl(path):
    """The triangles of a binary or ASCII STL file as an array (n, 3 corners, 3 coordinates), in the unit of the file"""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        raise StlError(tr("The file {name} can't be read").format(name=os.path.basename(path)))
    count = int.from_bytes(data[80:HEADER], "little") if len(data) >= HEADER else 0
    # a binary file can start with "solid" like an ASCII one, so its size decides; some have extra bytes at the end
    size = HEADER + count * TRIANGLE.itemsize
    ascii_file = data.lstrip()[:5].lower() == b"solid" and len(data) != size
    if not ascii_file and count > 0 and len(data) >= size:
        triangles = np.frombuffer(data, TRIANGLE, count, HEADER)["corners"].astype(float)
    else:
        try:
            triangles = np.array(VERTEX.findall(data), dtype="S32").astype(float)
        except ValueError:
            triangles = np.empty(0)
        if len(triangles) == 0 or len(triangles) % 3:
            raise StlError(tr("{name} is not a valid STL file").format(name=os.path.basename(path)))
        triangles = triangles.reshape(-1, 3, 3)
    if not np.isfinite(triangles).all():
        raise StlError(tr("{name} is not a valid STL file").format(name=os.path.basename(path)))
    return triangles
