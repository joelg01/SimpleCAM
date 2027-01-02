import os
import time

# Saving a file so that it is never half written: a crash or a power cut leaves the old or the new content.

TRIES = 5 # another program (OneDrive, a virus scanner) can hold the file for a moment
WAIT = 0.02 # s


def write_text(path, text):
    # the whole text goes into a file beside it, which then replaces the old one in one step
    temporary = path + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno()) # on the disk before it takes the place of the old one
        for attempt in range(TRIES):
            try:
                os.replace(temporary, path)
                return
            except PermissionError:
                if attempt == TRIES - 1:
                    raise
                time.sleep(WAIT)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def move_aside(path):
    # renames a damaged file to <name>.broken.json (.broken2.json, ...), an older one stays. Returns the new path
    base, extension = os.path.splitext(path)
    number = 1
    while os.path.exists(target := f"{base}.broken{number if number > 1 else ''}{extension}"):
        number += 1
    os.replace(path, target)
    return target
