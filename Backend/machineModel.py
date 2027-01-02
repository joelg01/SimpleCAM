import filecmp
import json
import os
import shutil
import tempfile
import zipfile
import zlib

import numpy as np

from Backend.i18n import tr
from Backend.machineLimits import DEFAULT_ACCELERATIONS, DEFAULT_SPINDLE, DEFAULT_VELOCITIES, MachineLimits
from Backend.rotaryFrame import rotation_x, rotation_y, rotation_z

DEFAULT_FOLDER = os.path.abspath(os.path.join(os.path.dirname(__file__), "../Machine"))
FILE_NAME = "machine.json"
VERSION = 2 # 1: position, pivot and mount in machine coordinates instead of from the zero of the parent
AXES = ("X", "Y", "Z", "A", "B", "C")
ROTARY = ("A", "B", "C")
DIRECTIONS = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}
DEFAULT_DIRECTION = {"X": "+X", "Y": "+Y", "Z": "+Z", "A": "+X", "B": "+Y", "C": "+Z"}
DEFAULT_LIMITS = {"X": (0.0, 235.0), "Y": (0.0, 235.0), "Z": (0.0, 152.0), # like Macros/printer.cfg
                  "A": (-180.0, 180.0), "B": (-180.0, 180.0), "C": (-180.0, 180.0)}
ANGLE_TOLERANCE = 1e-3 # degrees
TOOL, WORKPIECE = "tool", "workpiece" # what a part can carry
COLORS = ("#8c96a0", "#5b8fc7", "#6fae7c", "#d0a24c", "#b57bb8", "#c9705f", "#58b0b0")


class ConfigurationError(Exception):
    """A configuration can't be saved or imported, the text says why"""


def transform(rotation = None, translation = (0, 0, 0)):
    matrix = np.identity(4)
    if rotation is not None:
        matrix[:3, :3] = rotation
    matrix[:3, 3] = translation
    return matrix


def rotation_about(direction, degrees):
    # right hand rule around one of DIRECTIONS
    axis = np.abs(direction).argmax()
    return (rotation_x, rotation_y, rotation_z)[axis](degrees * direction[axis])


def on_increment(angle, increment):
    # whether an axis that only stops every increment degrees from 0 on can stop at this angle, increment 0: anywhere
    return increment <= 0 or abs(angle - round(angle / increment) * increment) < ANGLE_TOLERANCE


def next_stop(angle, change, increment):
    # where an axis turns to from angle by change, only to angles it can stop at: by whole increments, at least one. From
    # between two stops the first one only goes to the next stop. The handwheel does the same (Handwheel/src/Axes.h)
    if increment <= 0:
        return angle + change
    steps, tolerance = max(round(abs(change) / increment), 1), ANGLE_TOLERANCE / increment
    if change > 0:
        return (float(np.floor(angle / increment + tolerance)) + steps) * increment
    return (float(np.ceil(angle / increment - tolerance)) - steps) * increment


class MachinePart:
    """
    A part of the machine that moves as one piece: its STL file, the part it is attached to and the axis that moves
    it against that part. Its points (position, pivot, mount) are measured from the zero of that part (its position,
    the machine zero for a part attached to nothing) along the machine axes, with every axis at 0.
    """
    def __init__(self, id, name = "", file = ""):
        self.id = id
        self.name = name
        self.file = file # name of the STL in the folder of the model
        self.parent = None # id of the part it is attached to, None: the machine stands on it
        self.axis = "" # one of AXES, "" is fixed to its parent
        self.direction = "+X" # where it moves, or the axis it turns around, for a positive axis value
        self.pivot = [0.0, 0.0, 0.0] # a point on the axis of a rotary axis
        self.position = [0.0, 0.0, 0.0] # the zero of the STL, the parts attached to it are measured from there
        self.rotation = [0.0, 0.0, 0.0] # degrees around X, then Y, then Z of the machine
        self.carries = "" # TOOL or WORKPIECE on the one part that carries it, for the simulation
        self.mount = [0.0, 0.0, 0.0] # where: the spindle nose, or the point under the middle of the stock
        self.color = COLORS[0]
        self.visible = True

    KEYS = ("id", "name", "file", "parent", "axis", "direction", "pivot", "position", "rotation", "carries", "mount",
            "color", "visible")

    def to_dict(self):
        return {key: getattr(self, key) for key in self.KEYS}

    @classmethod
    def from_dict(cls, data):
        part = cls(int(data["id"]))
        for key in cls.KEYS[1:]:
            if key in data:
                setattr(part, key, data[key])
        for key in ("pivot", "position", "rotation", "mount"):
            values = [float(value) for value in getattr(part, key)]
            if len(values) != 3 or not np.isfinite(values).all():
                raise ValueError(key)
            setattr(part, key, values)
        part.name = str(part.name)
        part.file = os.path.basename(part.file) # only files of the folder
        if part.axis not in AXES:
            part.axis = ""
        if part.carries not in (TOOL, WORKPIECE):
            part.carries = ""
        if part.direction not in DIRECTIONS:
            part.direction = DEFAULT_DIRECTION.get(part.axis, "+X")
        return part

    def placement(self, origin = (0, 0, 0)):
        # from the STL file to the machine with all axes at 0, origin: the zero of the parent (MachineModel.origin)
        x, y, z = self.rotation
        return transform(rotation_z(z) @ rotation_y(y) @ rotation_x(x), np.add(origin, self.position))

    def motion(self, value, origin = (0, 0, 0)):
        # what the axis at this value does to the part, seen from its parent
        direction = np.array(DIRECTIONS[self.direction], dtype=float)
        if self.axis in ROTARY:
            rotation, pivot = rotation_about(direction, value), np.add(origin, self.pivot)
            return transform(rotation, pivot - rotation @ pivot)
        return transform(translation=direction * value if self.axis else (0, 0, 0))


def find(parts, id):
    return next((part for part in parts if part.id == id), None)


def ancestors(parts, part):
    # the parts it is attached to, from the next one to the first
    result = []
    part = find(parts, part.parent)
    while part is not None and part not in result:
        result.append(part)
        part = find(parts, part.parent)
    return result


class MachineModel:
    """
    The model of the machine: its parts, the travel of its axes, the increments of the rotary ones (0: they stop at any
    angle) and the machine data (the range of the spindle speed in
    RPM and the largest velocity of X, Y and Z in mm/min, which limit the RPM and feeds of the programs, and their
    acceleration in mm/s² for the time of the simulation), in machine.json of a folder that also holds the
    copies of the STL files. The page saves after every change.
    """
    def __init__(self, folder = DEFAULT_FOLDER):
        self.folder = folder
        self.parts = []
        self.limits = {axis: list(limits) for axis, limits in DEFAULT_LIMITS.items()}
        self.increments = dict.fromkeys(ROTARY, 0.0)
        self.spindle = list(DEFAULT_SPINDLE)
        self.velocities = dict(DEFAULT_VELOCITIES)
        self.accelerations = dict(DEFAULT_ACCELERATIONS)
        self.broken_file = None # where a machine.json that can't be read was moved to
        self.load()

    def file_path(self):
        return os.path.join(self.folder, FILE_NAME)

    def load(self):
        if not os.path.exists(self.file_path()):
            return # the file is created on save
        try:
            with open(self.file_path(), encoding="utf-8") as f:
                self.set_content(self.read(json.load(f)))
        except (ValueError, KeyError, TypeError, AttributeError):
            # kept beside it, the next save would overwrite it
            self.broken_file = os.path.join(self.folder, "machine.broken.json")
            os.replace(self.file_path(), self.broken_file)

    def set_content(self, content):
        (self.parts, self.limits, self.increments, self.spindle, self.velocities, self.accelerations) = content

    @staticmethod
    def read(data):
        # the parts, limits, increments, spindle range, velocities and accelerations of the content of a machine.json,
        # an error of Python if it isn't one. A file from before the machine data has the defaults
        parts = [MachinePart.from_dict(entry) for entry in data["parts"]]
        if len({part.id for part in parts}) < len(parts):
            raise ValueError("id")
        limits = {axis: list(values) for axis, values in DEFAULT_LIMITS.items()}
        for axis, (low, high) in data.get("limits", {}).items():
            if axis in AXES:
                limits[axis] = [float(low), float(high)]
                if not np.isfinite(limits[axis]).all():
                    raise ValueError(axis)
        increments = {axis: float(data.get("increments", {}).get(axis, 0.0)) for axis in ROTARY}
        if not all(np.isfinite(value) and value >= 0 for value in increments.values()):
            raise ValueError("increments")
        spindle = [float(value) for value in data.get("spindle", DEFAULT_SPINDLE)]
        velocities, accelerations = ({axis: float(data.get(key, {}).get(axis, value)) for axis, value in defaults.items()}
                                     for key, defaults in (("velocities", DEFAULT_VELOCITIES),
                                                           ("accelerations", DEFAULT_ACCELERATIONS)))
        if len(spindle) != 2 or not MachineModel.valid_spindle(*spindle):
            raise ValueError("spindle")
        if not all(np.isfinite(value) and value > 0 for value in [*velocities.values(), *accelerations.values()]):
            raise ValueError("velocities")
        for part in parts: # a parent that is missing or a circle would lose the part
            if find(parts, part.parent) is None or part in ancestors(parts, part):
                part.parent = None
        if data.get("version", 1) < 2: # the same machine, its points now measured from the zero of the parent
            zeros = {part.id: np.array(part.position) for part in parts}
            for part in parts:
                origin = zeros[part.parent] if part.parent is not None else np.zeros(3)
                MachineModel.move_points(part, -origin)
        return parts, limits, increments, spindle, velocities, accelerations

    @staticmethod
    def valid_spindle(low, high):
        # both the same for a spindle with one speed
        return bool(np.isfinite([low, high]).all()) and 1 <= low <= high

    def machine_limits(self):
        return MachineLimits(self.spindle, self.velocities, accelerations=self.accelerations)

    def has_machine_data(self):
        return (self.spindle != list(DEFAULT_SPINDLE) or self.velocities != DEFAULT_VELOCITIES
                or self.accelerations != DEFAULT_ACCELERATIONS)

    def text(self):
        # the content of machine.json
        data = {"version": VERSION, "spindle": self.spindle, "velocities": self.velocities,
                "accelerations": self.accelerations, "limits": self.limits, "increments": self.increments,
                "parts": [part.to_dict() for part in self.parts]}
        return json.dumps(data, indent=2, ensure_ascii=False)

    def save(self):
        os.makedirs(self.folder, exist_ok=True)
        with open(self.file_path(), "w", encoding="utf-8") as f:
            f.write(self.text())

    ############################### Configurations

    def export_configuration(self, path):
        # the whole model in one .zip: machine.json and the STL files
        files = sorted({part.file for part in self.parts})
        missing = [name for name in files if not os.path.isfile(os.path.join(self.folder, name))]
        if missing:
            raise ConfigurationError(tr("These STL files are missing: {files}").format(files=", ".join(missing)))
        unfinished = path + ".tmp" # an existing configuration is only replaced by a complete one
        try:
            with zipfile.ZipFile(unfinished, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(FILE_NAME, self.text())
                for name in files:
                    archive.write(os.path.join(self.folder, name), name)
            os.replace(unfinished, path)
        except OSError as error:
            if os.path.exists(unfinished):
                os.remove(unfinished)
            raise ConfigurationError(str(error))

    def import_configuration(self, path):
        # replaces the model by a saved one. Everything is read before anything changes, a bad file changes nothing
        with tempfile.TemporaryDirectory() as folder:
            try:
                with zipfile.ZipFile(path) as archive:
                    content = self.read(json.loads(archive.read(FILE_NAME).decode("utf-8")))
                    parts = content[0]
                    for name in {part.file for part in parts}:
                        with archive.open(name) as source, open(os.path.join(folder, name), "wb") as target:
                            shutil.copyfileobj(source, target)
            except (zipfile.BadZipFile, ValueError, KeyError, TypeError, AttributeError, RuntimeError, EOFError,
                    zlib.error, OSError):
                raise ConfigurationError(tr("{name} is not a valid machine configuration").format(
                    name=os.path.basename(path)))
            try:
                # a file of the old model with the same name but another content stays until the new one is saved
                names = {name: self.copy_file(os.path.join(folder, name)) for name in {part.file for part in parts}}
            except OSError as error:
                raise ConfigurationError(str(error))
        for part in parts:
            part.file = names[part.file]
        old = {part.file for part in self.parts}
        self.set_content(content)
        self.save()
        for name in old:
            self.remove_file(name)

    ############################### Parts

    def get(self, id):
        return find(self.parts, id)

    def children(self, parent):
        # parent: a part, None for the ones that are attached to nothing
        id = None if parent is None else parent.id
        return [part for part in self.parts if part.parent == id]

    def ancestors(self, part):
        return ancestors(self.parts, part)

    def origin(self, part):
        # the zero of the part it is attached to in machine coordinates with every axis at 0, its points start there
        return sum((np.array(other.position, dtype=float) for other in self.ancestors(part)), np.zeros(3))

    def placement(self, part):
        return part.placement(self.origin(part))

    def mount(self, part):
        # where it carries the tool or the workpiece in machine coordinates with every axis at 0
        return self.origin(part) + part.mount

    def pivot(self, part):
        return self.origin(part) + part.pivot

    def set_parent(self, part, parent):
        # parent: an id or None. The part stays where it is, its points are measured from the new zero
        shift = self.origin(part)
        part.parent = parent
        self.move_points(part, shift - self.origin(part))

    @staticmethod
    def move_points(part, shift):
        # the points a part uses, the others stay as they are
        keys = ["position"] + ["pivot"] * (part.axis in ROTARY) + ["mount"] * bool(part.carries)
        for key in keys:
            setattr(part, key, [round(float(value), 6) for value in np.add(getattr(part, key), shift)])

    def possible_parents(self, part):
        # not itself and nothing that hangs on it
        return [other for other in self.parts if other is not part and part not in self.ancestors(other)]

    def carrier(self, kind):
        # the part that carries the TOOL or the WORKPIECE, None if none is chosen
        return next((part for part in self.parts if part.carries == kind), None)

    def set_carrier(self, part, kind, mount):
        # kind "" for nothing; only one part carries the tool and one the workpiece
        for other in self.parts:
            if kind and other.carries == kind:
                other.carries = ""
        part.carries, part.mount = kind, [float(value) for value in mount]

    def used_axes(self):
        return [axis for axis in AXES if any(part.axis == axis for part in self.parts)]

    def used_increments(self):
        # axis: increment of the rotary axes that only stop at fixed angles
        return {axis: value for axis, value in self.increments.items() if value > 0 and axis in self.used_axes()}

    def angle_problem(self, axis, angle):
        # why a rotary axis can't stop at this angle, "" if it can or if the model has no rotary axes that say so
        rotary = [used for used in self.used_axes() if used in ROTARY]
        if not rotary or angle == 0:
            return ""
        if axis not in rotary:
            return tr("The machine model has no {axis} axis.").format(axis=axis)
        low, high = self.limits[axis]
        if not low - ANGLE_TOLERANCE <= angle <= high + ANGLE_TOLERANCE:
            return tr("{axis} can't turn to {angle}°, its travel in the machine model is {low}° to {high}°.").format(
                axis=axis, angle=f"{angle:g}", low=f"{low:g}", high=f"{high:g}")
        increment = self.increments[axis]
        if not on_increment(angle, increment):
            below = np.floor(angle / increment) * increment
            near = [f"{value:g}°" for value in (below, below + increment) if low <= value <= high]
            return tr("{axis} can't stop at {angle}°, only every {increment}° (machine model). Nearest: {near}.").format(
                axis=axis, angle=f"{angle:g}", increment=f"{increment:g}", near=", ".join(near))
        return ""

    def add(self, stl_path):
        # a new part with a copy of this STL file
        part = MachinePart(max((part.id for part in self.parts), default=0) + 1,
                           os.path.splitext(os.path.basename(stl_path))[0], self.copy_file(stl_path))
        part.color = COLORS[len(self.parts) % len(COLORS)]
        self.parts.append(part)
        return part

    def replace_file(self, part, stl_path):
        # another STL for the part; returns the file it had, for remove_file once the model is saved
        old = part.file
        part.file = self.copy_file(stl_path)
        return old

    def delete(self, part):
        # what hangs on it goes to its parent and stays where it is
        for child in self.children(part):
            self.set_parent(child, part.parent)
        self.parts.remove(part)

    ############################### Files

    def stl_path(self, part):
        return os.path.join(self.folder, part.file)

    def copy_file(self, path):
        # copies an STL into the folder and returns its name there, a file with the same content is used again
        os.makedirs(self.folder, exist_ok=True)
        stem, extension = os.path.splitext(os.path.basename(path))
        name, number = stem + extension, 2
        while os.path.exists(os.path.join(self.folder, name)):
            if filecmp.cmp(path, os.path.join(self.folder, name), shallow=False):
                return name
            name, number = f"{stem}_{number}{extension}", number + 1
        shutil.copyfile(path, os.path.join(self.folder, name))
        return name

    def remove_file(self, name):
        # the copy of a deleted or replaced part, if no other part uses it
        path = os.path.join(self.folder, name)
        if name and not any(part.file == name for part in self.parts) and os.path.isfile(path):
            os.remove(path)

    ############################### Motion

    def transforms(self, values):
        # id: 4 x 4 matrix that moves the part from where it is with all axes at 0, for axis values {"X": 10, ...}
        result = {}

        def walk(parent, matrix):
            for part in self.children(parent):
                result[part.id] = matrix @ part.motion(values.get(part.axis, 0.0), self.origin(part))
                walk(part, result[part.id])
        walk(None, np.identity(4))
        return result
