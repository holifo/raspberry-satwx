#!/usr/bin/env python3
"""Passes recorded before v1.16.0 that the satellite itself spoiled (a bare carrier without data, as
METEOR-M2 3 on 26-28/12/2026): looked for in their saved full-size spectrograms, so they stop
counting against the station (Statistics, the expected quality, the reasons on the site).

Usage: carrier_backfill.py IMAGE_OUTPUT DB TLE LAT LON
Looks once at each Meteor pass of the last 60 days with a quality under 40 and no carrier_s yet.
"""
import os
import sqlite3
import sys
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'image_processors'))
import spectrogram as S      # noqa: E402

LEFT, TOP, PAD, SPAN, ROW_S = 70, 110, 14, 2 * S.SPAN_HZ, 0.5       # as spectrogram.py full_waterfall draws it


def levels(path):
    """The waterfall's numbers, from its colours (0-35, about dB)."""
    a = np.asarray(Image.open(path).convert('RGB')).astype(np.int32)[TOP:-PAD, LEFT:-PAD]
    lut = S.colour_lut().astype(np.int32)
    g = np.stack(np.meshgrid(*[np.arange(0, 256, 8) + 4] * 3, indexing='ij'), -1).reshape(-1, 3)
    near = ((g[:, None] - lut[None]) ** 2).sum(-1).argmin(-1)
    q = a >> 3
    return near[q[..., 0] * 1024 + q[..., 1] * 32 + q[..., 2]].astype(np.float32) / 255 * 35


def main(images, db_file, tle, lat, lon):
    db = sqlite3.connect(db_file, timeout=30)
    rows = db.execute("""SELECT d.id, d.pass_start, d.file_path, p.sat_name, IFNULL(d.decoded, 1)
                         FROM decoded_passes d JOIN predict_passes p ON p.pass_start = d.pass_start
                         WHERE p.sat_name LIKE 'METEOR%' AND d.carrier_s IS NULL AND IFNULL(d.quality, 0) < 40
                           AND d.pass_start > ?""", (int(time.time()) - 60 * 86400,)).fetchall()
    found = 0
    for pid, start, path, sat, decoded in rows:
        f = os.path.join(images, '%s-spectrogram-full.jpg' % path)
        if not os.path.isfile(f):
            continue
        try:
            d = levels(f)
            dop = S.doppler(tle, sat, lat, lon, start + np.arange(len(d)) * ROW_S, 137.9e6)
            if dop is None:
                continue
            s = int(round(S.satellite_carrier(d, SPAN, dop).sum() * ROW_S))
        except Exception as e:
            print('%s: %s' % (path, e), file=sys.stderr)
            continue
        db.execute('UPDATE decoded_passes SET carrier_s = ? WHERE id = ?', (s, pid))
        if s >= 120 and not decoded:
            db.execute("UPDATE predict_passes SET fail_reason = 'sat_fault' WHERE pass_start = ? AND fail_reason IN "
                       "('no_lock', 'no_signal', 'too_short', 'no_images')", (start,))
            found += 1
        db.commit()
    print('%d of %d passes were spoiled by the satellite' % (found, len(rows)))


if __name__ == '__main__':
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    main(*sys.argv[1:])
