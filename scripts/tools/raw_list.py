#!/usr/bin/env python3
"""The raw recordings of Meteor passes (v1.17.0, common.sh raw_prune, docs/raw_recordings.md).

    raw_list.py DIR KEEP OUT.json     deletes what is over KEEP (prints each name), writes the list

Kept: the newest KEEP passes, and the newest KEEP weak ones (quality under 60, unless the satellite
itself was at fault). A recording without its numbers (<base>.json) belongs to a pass being recorded
or one that was cut off: deleted after three hours.
"""
import glob
import json
import os
import sys
import time

WEAK = 60


def numbers(path):
    try:
        with open(path[:-4] + '.json') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def choose(items, keep):
    """items: [(name, numbers)], names sort by time within a satellite: 'start' decides. Returns the kept names."""
    items = sorted(items, key=lambda i: i[1].get('start') or 0, reverse=True)
    weak = [n for n, d in items if (d.get('quality') or 0) < WEAK and (d.get('carrier_s') or 0) < 120]
    return set([n for n, _ in items][:keep] + weak[:keep])


def main(folder, keep, out):
    files = {os.path.basename(f)[:-4]: f for f in glob.glob(os.path.join(folder, '*.cu8'))}
    items, gone = [], []
    for name, f in files.items():
        d = numbers(f)
        if d:
            items.append((name, d))
        elif time.time() - os.path.getmtime(f) > 3 * 3600:
            gone.append(name)
    kept = choose(items, keep)
    gone += [n for n, _ in items if n not in kept]
    for n in gone:
        os.remove(files[n])
        print(n)
    for j in glob.glob(os.path.join(folder, '*.json')):
        if not os.path.exists(j[:-5] + '.cu8'):
            os.remove(j)
    d = {n: dict(v, mb=round(os.path.getsize(files[n]) / 1e6)) for n, v in items if n in kept}
    with open(out + '.tmp', 'w') as f:
        json.dump(d, f)
    os.chmod(out + '.tmp', 0o644)
    os.replace(out + '.tmp', out)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3])
