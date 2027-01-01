#!/usr/bin/env python3
"""A raw recording made ready for decoding again (v1.17.0, scripts/redecode_meteor.sh).

    raw_clean.py IN.cu8 OUT.cs16 [RATE]     prints the steady lines taken out and the new sample rate

Cuts the recording to a quarter of its width (256 kHz of 1.024 MHz, more than the signal and its
Doppler shift need) and takes out the narrow lines that stay on one frequency all pass: interference
made near the station, which SatDump's live decoding has to live with. Unlike the live decoder this
can look at the whole pass before it starts.
"""
import sys

import numpy as np

N = 16384                   # FFT size: 62.5 Hz a bin at 1.024 MS/s
HOP = N // 2
CUT = 4
SIGNAL = 62e3               # the signal and its Doppler shift: +/- this
OVER = 6.0                  # dB a line stands above its neighbours
MAX_SHARE = 0.12            # never take out more of the signal than this


def blocks(f, n):
    while True:
        b = np.fromfile(f, np.uint8, 2 * n)
        if len(b) < 2:
            return
        b = b[:len(b) // 2 * 2].astype(np.float32) - 127.5
        yield b[0::2] + 1j * b[1::2]


def lines(path, rate):
    """The bins (a mask, fftfreq order) of steady lines near the signal: seen in most parts of the pass."""
    size = __import__('os').path.getsize(path) // 2
    parts = min(40, size // (N * 64))
    if parts < 4:
        return np.zeros(N, bool)
    hits = np.zeros(N)
    win = np.hanning(N)
    with open(path, 'rb') as f:
        for p in range(parts):
            f.seek(int(p * (size - N * 64) / max(1, parts - 1)) * 2)
            x = next(blocks(f, N * 64))
            s = (np.abs(np.fft.fft(x[:len(x) // N * N].reshape(-1, N) * win, axis=1)) ** 2).mean(axis=0)
            db = np.fft.fftshift(10 * np.log10(s + 1e-9))
            w = 48                                       # the floor: the median of +/-3 kHz around
            pad = np.pad(db, w, mode='wrap')
            floor = np.median(np.lib.stride_tricks.sliding_window_view(pad, 2 * w + 1), axis=1)
            hits += db - floor > OVER
    m = hits >= 0.5 * parts
    m = np.convolve(m, np.ones(3), 'same') > 0           # one bin more on each side
    hz = (np.arange(N) - N // 2) * rate / N
    inside = np.abs(hz) <= SIGNAL
    if m[inside].mean() > MAX_SHARE:
        m[inside] = False                                # that many is no longer interference: leave it
    return np.fft.ifftshift(m)


def main(src, dst, rate=1.024e6):
    bad = lines(src, rate)
    hz = np.fft.fftfreq(N, 1 / rate)
    edge = rate / CUT / 2
    keep = np.clip((edge * 0.94 - np.abs(hz)) / (edge * 0.1) + 1, 0, 1)         # a soft edge
    keep[bad] = 0
    m = N // CUT
    sel = np.r_[0:m // 2, N - m // 2:N]
    win = np.sqrt(np.hanning(N + 1)[:N]).astype(np.float32)                     # squared, these add up to 1
    wout = win[::CUT]
    old, tail, scale = np.zeros(HOP, np.complex64), np.zeros(m // 2, np.complex64), None
    with open(src, 'rb') as f, open(dst, 'wb') as out:
        for x in blocks(f, HOP * 256):
            x = x[:len(x) // HOP * HOP]
            if not len(x):
                break
            y = np.concatenate([old, x])
            fr = np.lib.stride_tricks.sliding_window_view(y, N)[::HOP] * win
            s = np.fft.ifft(np.fft.fft(fr, axis=1)[:, sel] * keep[sel], axis=1) * wout / CUT
            old = x[-HOP:]
            r = np.empty((len(s), m // 2), np.complex64)
            r[0] = tail + s[0, :m // 2]
            r[1:] = s[:-1, m // 2:] + s[1:, :m // 2]
            tail = s[-1, m // 2:]
            r = r.ravel()
            if scale is None:
                scale = 2500 / max(1e-3, float(np.sqrt(np.mean(np.abs(r) ** 2))))
            o = np.empty(2 * len(r), np.float32)
            o[0::2], o[1::2] = r.real, r.imag
            np.clip(o * scale, -32767, 32767).astype('<i2').tofile(out)
    # the middle line is the receiver's own (DC): out too, but no interference to name
    inside = np.sort(hz[bad & (np.abs(hz) <= SIGNAL) & (np.abs(hz) > 150)])
    groups = np.split(inside, np.where(np.diff(inside) > 200)[0] + 1) if len(inside) else []
    print('%d %s' % (rate / CUT, ' '.join('%+.1f' % (g.mean() / 1e3) for g in groups)))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], *map(float, sys.argv[3:4]))
