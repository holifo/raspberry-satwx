#!/usr/bin/env python3
"""Asking Raspberry-AeroLink on the same Pi for the dongle (v1.8.0, docs/two_projects.md).

It listens to aircraft on the Meteor dongle between passes. For the Meteor passes it stops by itself
(satwx-passes.json, satwx-live.json); a band scan, self-test or gain sweep says so here:

    with sharing.borrowed(index, seconds): …     writes ~/.ground-station/satwx-scan.json
                                                 {"index", "start", "end", "pid"}, waits until
                                                 Raspberry-AeroLink has let go (up to 6 s) and
                                                 takes the file away at the end
"""
import contextlib
import json
import os
import time

SHARED = os.path.expanduser('~/.ground-station')
WAIT = 6


def _held(index, shared):
    """Raspberry-AeroLink has dongle index now (holds/<pid>: "<index> <serial> aerolink")."""
    d = os.path.join(shared, 'holds')
    try:
        names = os.listdir(d)
    except OSError:
        return False
    for n in names:
        try:
            with open(os.path.join(d, n)) as f:
                h = f.read().split()
            os.kill(int(n), 0)
        except (OSError, ValueError):
            continue
        if len(h) > 2 and h[0] == str(index) and h[2] == 'aerolink':
            return True
    return False


@contextlib.contextmanager
def borrowed(index, seconds, shared=None):
    shared = shared or SHARED
    note = os.path.join(shared, 'satwx-scan.json')
    now = time.time()
    try:
        with open(note + '.tmp', 'w') as f:
            json.dump({'index': str(index), 'start': int(now), 'end': int(now + seconds), 'pid': os.getpid()}, f)
        os.replace(note + '.tmp', note)
        while _held(index, shared) and time.time() < now + WAIT:
            time.sleep(0.2)
    except OSError:
        pass                          # no shared folder: nobody to ask
    try:
        yield
    finally:
        try:
            os.remove(note)
        except OSError:
            pass
