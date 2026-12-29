"""
Runs one collision check of Backend/collisions.py in its own process, started as `python -m Backend.collisionWorker`
(VisualizationPanel). In a thread of the app it would hardly get any time: its many small numpy calls wait for the
interpreter lock while the main thread plays the simulation. Reads (language, kind, arguments) pickled from stdin and
writes the list of Collisions pickled to stdout. A newer check kills the process.
"""
import pickle
import sys

KERNEL_MOVES = 20_000 # with fewer moves numpy is done before Numba is loaded


def main():
    output = sys.stdout.buffer
    sys.stdout = sys.stderr # nothing else may end up in the result
    language, kind, arguments = pickle.load(sys.stdin.buffer)
    from Backend import i18n
    i18n.set_language(language)
    from Backend import collisions, materialRemoval
    if kind == "tool":
        if len(arguments[0].kinds) > KERNEL_MOVES:
            materialRemoval.load_kernels()
        result = collisions.tool_collisions(*arguments)
    else:
        result = collisions.machine_collisions(*arguments)
    pickle.dump(result, output)
    output.flush()


if __name__ == "__main__":
    main()
