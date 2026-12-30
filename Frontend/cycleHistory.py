import json
from datetime import datetime

from Frontend.recentPrograms import settings

# the single cycles sent to the machine last, newest first, in the settings of the user like the recent programs.
# An entry is {"time": ISO time, "tool": T number, "cycle": Cycle.to_data()}
KEY = "single_cycle_history"
COUNT = 50


def new_entry(cycle, tool_number):
    # through JSON, so later changes of the cycle don't reach it
    return json.loads(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), "tool": tool_number,
                                  "cycle": cycle.to_data()}))


def valid(entry):
    try:
        datetime.fromisoformat(entry["time"])
        return isinstance(entry["cycle"]["params"], dict) and "tool" in entry
    except (KeyError, TypeError, ValueError):
        return False


def saved_entries():
    try:
        entries = json.loads(settings().value(KEY, "[]"))
    except (TypeError, ValueError):
        return []
    return [entry for entry in entries if valid(entry)] if isinstance(entries, list) else []


def save_entries(entries):
    settings().setValue(KEY, json.dumps(entries[:COUNT]))


def add_entry(entry):
    # the same cycle with the same tool and values only once, at the time it was sent last
    save_entries([entry] + [old for old in saved_entries()
                            if (old["tool"], old["cycle"]) != (entry["tool"], entry["cycle"])])
