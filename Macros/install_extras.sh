#!/bin/bash
# Links the Klipper extras in this folder (rotary_frame.py, emergency_stop.py, ...) into Klipper.
# Run it on the Klipper host as the normal user, again after adding an extra or reinstalling Klipper:
#     bash ~/printer_data/config/install_extras.sh
# Klipper in another folder than ~/klipper:
#     bash ~/printer_data/config/install_extras.sh /path/to/klipper

set -eu

config="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
klipper="${1:-$HOME/klipper}"
extras="$klipper/klippy/extras"

if [ "$(id -u)" -eq 0 ]; then
    echo "Run this as the normal user, without sudo." >&2
    exit 1
fi
if [ ! -d "$extras" ]; then
    echo "No Klipper found in $klipper, give its folder: bash $0 /path/to/klipper" >&2
    exit 1
fi

found=0
failed=0
for file in "$config"/*.py; do
    # only Klipper extras, not other scripts
    grep -q '^def load_config' "$file" 2>/dev/null || continue
    found=1
    name="$(basename "$file")"
    link="$extras/$name"

    if [ -e "$link" ] && [ ! -L "$link" ]; then
        echo "SKIPPED $name: $link is a real file, not a link. If it is an old copy, delete it and run this again." >&2
        failed=1
        continue
    fi
    if [ "$(readlink "$link" || true)" = "$file" ]; then
        echo "ok      $name"
    else
        ln -sfn "$file" "$link"
        echo "linked  $name"
    fi

    # so that git doesn't show Klipper as changed (Moonraker's update manager)
    if [ -d "$klipper/.git" ]; then
        exclude="$klipper/.git/info/exclude"
        mkdir -p "$(dirname "$exclude")"
        if ! grep -qxF "klippy/extras/$name" "$exclude" 2>/dev/null; then
            # on its own line, also if the last one has no line end
            [ ! -s "$exclude" ] || [ -z "$(tail -c 1 "$exclude")" ] || echo >> "$exclude"
            echo "klippy/extras/$name" >> "$exclude"
        fi
    fi
done

if [ "$found" -eq 0 ]; then
    echo "No Klipper extras in $config." >&2
    exit 1
fi
echo "Restart Klipper to load them, not while a job runs: sudo systemctl restart klipper"
exit "$failed"
