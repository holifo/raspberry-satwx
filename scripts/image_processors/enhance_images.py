#!/usr/bin/env python3
"""The last touches to a Meteor pass's swath pictures (v1.20.0, setting enhance_images, docs/picture_enhancements.md).

    enhance_images.py DIR [PLAIN_DIR]

DIR is SatDump's "MSU-MR (Filled)", PLAIN_DIR its "MSU-MR" (the same pictures before SatDump filled the gaps: they
say what was really received). Run after drop_dark_images.py and before the legends are drawn. In place:

  missing data   parts that were not received are left dark. SatDump draws them as thick cloud (MCIR, 3.9 um), as clear
                 sky (MSA) or smears the last good line over them. Gaps up to MAX_FILL lines stay filled. An end of the pass
                 that is mostly missing is cut off, from every picture alike, so they still lie on one another.
  cloud detail   MSA only: thick cloud is clipped to white there; its shading is taken from channels 1 and 2.
  dark land      MSA only: large dark land areas are lifted.
  sharpening     the colour pictures, lightly, never noise or the map's lines.

The single-channel pictures (MSU-MR_Channel_N) keep their received values; only the empty ends go. Prints one line for
the log. Never fails the pass: on any error the pictures stay as they were.
"""
import glob
import os
import re
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, maximum_filter1d, minimum_filter, minimum_filter1d, maximum_filter

MAX_FILL = 40                 # lines: SatDump's filling of a gap up to this is believable
DARK = (17, 19, 24)           # a part that was not received
KEEP_ROWS = 300               # never cut a pass shorter than this
LUMA = np.array([.299, .587, .114], np.float32)


def load(path, mode):
    return np.asarray(Image.open(path).convert(mode))


def write(a, path):
    Image.fromarray(a).save(path + '.tmp.png', compress_level=3)
    os.replace(path + '.tmp.png', path)


def channel(d, n):
    p = os.path.join(d, 'msu_mr_MSU-MR_Channel_%d_corrected.png' % n)
    return load(p, 'L') if os.path.isfile(p) else None


def lost(a, fill=MAX_FILL):
    """Where a channel (as received) has nothing: blocks of zeros (not single dark pixels) more than FILL lines high."""
    z = a == 0
    z = maximum_filter(minimum_filter(z, 7), 7)
    n = fill + 1
    return maximum_filter1d(minimum_filter1d(z, n, axis=0), n, axis=0)


def span(share):
    """(first, last + 1) of the lines worth keeping: the stretch with the most received minus missing picture."""
    v = 1 - 2 * np.asarray(share, np.float64)
    best, out, run, start = 0.0, (0, len(v)), 0.0, 0
    for i, x in enumerate(v):
        if run <= 0:
            run, start = 0.0, i
        run += x
        if run > best:
            best, out = run, (start, i + 1)
    return out if out[1] - out[0] >= min(KEEP_ROWS, len(v)) else (0, len(v))


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grow(small, shape):
    return np.asarray(Image.fromarray(small.astype(np.float32)).resize(shape[::-1], Image.BICUBIC))


def msa(a, light):
    """MSA (uint8 RGB) with the clouds' shading from LIGHT (channels 1 and 2, float) and the dark land lifted: new brightness."""
    lum = a @ LUMA
    spread = (a.max(2).astype(np.int16) - a.min(2)).astype(np.float32)
    w = gaussian_filter(step(lum, 165, 230) * (1 - step(spread, 25, 60)), 2)
    f = 4
    ws, ls = w[::f, ::f], light[::f, ::f]
    detail = 0
    for sigma, k in ((32, 1.5), (7, 1.3)):                     # large shapes, then texture
        n = gaussian_filter(ws, sigma / f) + .02
        mean = gaussian_filter(ws * ls, sigma / f) + .02 * ls
        detail = detail + k * (light - grow(mean / n, lum.shape))
    detail = 42 * np.tanh(detail / 42)
    new = lum + w * (detail - 26 * step(lum, 200, 250))
    # land: greener or redder than blue, not cloud, not sea; lifted where a wide area of it is dark
    s = a[::8, ::8].astype(np.float32)
    dark = s @ LUMA
    land = ((s[..., 1] > s[..., 2] + 3) & (dark > 8) & (w[::8, ::8] < .3)).astype(np.float32)
    n = gaussian_filter(land, 22) + .05
    mean = grow((gaussian_filter(land * dark, 22) + .05 * 80) / n, lum.shape)
    gain = np.clip((84 / np.maximum(mean, 20)) ** .7, 1, 1.9)
    green = a[..., 1].astype(np.float32) - a[..., 2]
    gain = 1 + (gain - 1) * (1 - w) * step(lum, 8, 26) * step(green, -6, 4)
    return lum, new * gain, gain


def sharpen(lum, amount=.6):
    h = lum - gaussian_filter(lum, 1.3)
    return lum + amount * h * np.clip(np.abs(h) / 2 - .5, 0, 1)   # small differences are noise


def recolour(a, old, new, gain=None):
    r = np.clip((new + 4) / (old + 4), .3, 3)
    out = np.empty(a.shape, np.uint8)
    grey = new if gain is not None else None
    for c in range(3):
        x = a[..., c] * r
        if gain is not None:                                     # a lifted green would glow: a little less colour
            x = grey + (x - grey) * (1 - .3 * (gain - 1))
        out[..., c] = np.clip(x, 0, 255)
    return out


def main(d, plain=None):
    received, share = {}, {}
    for n in range(1, 7):
        a = channel(plain, n) if plain else None
        b = channel(d, n)
        if a is None or (b is not None and a.shape != b.shape):
            a = b
        if a is not None:
            received[n], share[n] = lost(a), lost(a, 16).mean(1)
    if not received:
        print('Picture enhancements: no channel pictures, nothing done')
        return
    shape = next(iter(received.values())).shape
    received = {n: m for n, m in received.items() if m.shape == shape}
    top, end = span(np.mean([share[n] for n in received], axis=0))
    notes = []
    if (top, end) != (0, shape[0]):
        notes.append('%d of %d lines cut off the ends (hardly anything received)' % (shape[0] - (end - top), shape[0]))
    missing = np.mean([m[top:end].mean() for m in received.values()])
    if missing > .001:
        notes.append('%.1f %% left dark (not received)' % (missing * 100))

    light = [channel(d, n) for n in (1, 2)]
    light = [x[top:end].astype(np.float32) for x in light if x is not None and x.shape == shape]
    light = sum(light) / len(light) if light else None

    done = 0
    for path in sorted(glob.glob(os.path.join(glob.escape(d), '*_corrected.png'))):
        name = os.path.basename(path)[:-len('_corrected.png')]
        full = load(path, 'RGB' if Image.open(path).mode not in ('L', 'I;16', 'I') else 'L')
        if full.shape[:2] != shape:
            continue
        a = full[top:end]
        if re.search(r'Channel_\d$', name):
            if (top, end) != (0, shape[0]):
                write(a, path)
            continue
        # the channels it is made of: channel 4 (or 5, 6) for the infrared ones, the daylight ones otherwise
        infra = re.search(r'MCIR|_IR_|Thermal', name)
        need = [n for n in received if (n > 3) == bool(infra)] or list(received)
        if re.search('124', name):
            need = [n for n in (1, 2, 4) if n in received] or need
        gone = np.logical_or.reduce([received[n][top:end] for n in (need[:1] if infra else need)])
        lines = None                                             # the map's lines, drawn on a copy of the same picture
        mpath = path[:-4] + '_map.png'
        if os.path.isfile(mpath):
            m = load(mpath, 'RGB')
            if m.shape[:2] == shape:
                m = m[top:end]
                base = a if a.ndim == 3 else a[..., None]
                lines = (np.abs(m.astype(np.int16) - base).max(2) > 12)
        if a.ndim == 3:
            if '_MSA' in name and light is not None:
                old, new, gain = msa(a, light)
                out = recolour(a, old, sharpen(new), gain)
            else:
                old = a @ LUMA
                out = recolour(a, old, sharpen(old))
            out[gone] = DARK
        else:
            out = a.copy()
            out[gone] = DARK[1]
        write(out, path)
        if lines is not None:
            if out.ndim == 2:
                out = np.repeat(out[..., None], 3, axis=2)
            out[lines] = m[lines]
            write(out, mpath)
        done += 1
    print('Picture enhancements: %d pictures%s' % (done, ''.join('; ' + n for n in notes)))


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    try:
        main(*sys.argv[1:])
    except Exception as e:                                       # never stop the pass for this
        print('Picture enhancements: stopped (%s: %s), the rest stay as they were' % (type(e).__name__, e))
