import os

from PySide6.QtCore import QSettings

# the programs opened, created or saved last, newest first, in the settings of the user (on Windows the registry)
ORGANIZATION = "SimpleCAM"
APPLICATION = "SimpleCAM"
KEY = "recent_programs"
COUNT = 8


def settings():
    return QSettings(ORGANIZATION, APPLICATION)


def recent_programs():
    # the paths that still exist
    value = settings().value(KEY, [])
    if isinstance(value, str):
        value = [value] # a list of one entry comes back as a plain string
    return [path for path in value or [] if os.path.isfile(path)]


def add_recent_program(path):
    path = os.path.abspath(path)
    paths = [path] + [p for p in recent_programs() if os.path.normcase(p) != os.path.normcase(path)]
    settings().setValue(KEY, paths[:COUNT])


def menu_labels(paths):
    # the file names, with the folder where two programs have the same name
    names = [os.path.basename(path) for path in paths]
    return [f"{name}  ({os.path.basename(os.path.dirname(path))})" if names.count(name) > 1 else name
            for name, path in zip(names, paths)]
