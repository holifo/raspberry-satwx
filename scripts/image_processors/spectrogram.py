#!/usr/bin/env python3
#
# Purpose: Record and draw a spectrogram (waterfall) of a Meteor pass.
#
# SatDump live does not keep the radio samples, so there is no recording to analyse afterwards.
# Instead, receive_meteor.sh starts SatDump with its built-in web server and FFT
# (--http_server 127.0.0.1:PORT --fft_enable), and this script polls http://127.0.0.1:PORT/api
# twice a second during the pass. Each answer holds the current spectrum (fft_values, dB, centred
# on the tuned frequency) and the demodulator / decoder state (SNR, frequency offset, Viterbi
# lock, deframer lock). When the pass is over it draws:
#   - the waterfall around the Meteor signal (time down, frequency across)
#   - SNR over time, shaded where the decoder had a lock, with the satellite elevation
#
# Usage:
#   spectrogram.py record <port> <samplerate_hz> <timeout_s> <data.npz> [frequency_mhz]
#   spectrogram.py render <data.npz> <out.png> <sat_name> <tle_file> <lat> <lon> <min_elev>
#
# "record" waits up to 90 s for SatDump's web server, stops when SatDump reports timeout_left 0,
# stops answering, or after timeout + 120 s, and saves what it got.

import datetime
import json
import sys
import time
import urllib.request

import numpy as np

SAT_COLOURS = {'METEOR-M2 3': '#f2b33d', 'METEOR-M2 4': '#4fd1c5'}
BG, PANEL, GRID, TEXT, DIM, FAINT = '#0a1220', '#07101c', '#1c2d44', '#dbe4ee', '#8fa3b8', '#5d7390'
LOCK = '#5fd38a'
POLL_S = 0.5             # SatDump's FFT is updated 4 times a second: a row every 0.5 s
SPAN_HZ = 160e3          # show +/-160 kHz around the tuned frequency (LRPT is ~120 kHz wide)

CMAP_STOPS = ['#07101c', '#14284a', '#1f5a8a', '#2fa0a0', '#f2d06b', '#fff6d8']


def colour_lut():
  """256 RGB colours of the waterfall palette (the same as the cards')."""
  stops = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in CMAP_STOPS], dtype=float)
  x = np.linspace(0, 1, 256) * (len(stops) - 1)
  i = np.minimum(x.astype(int), len(stops) - 2)
  f = (x - i)[:, None]
  return (stops[i] * (1 - f) + stops[i + 1] * f).astype(np.uint8)


def pool_cols(a, cols):
  """Max-pool the columns of a down to about `cols`, so a narrow signal survives on a card."""
  k = max(1, a.shape[1] // cols)
  n = a.shape[1] // k * k
  return a[:, :n].reshape(a.shape[0], -1, k).max(axis=2) if k > 1 else a


def full_name(out_file, what):
  """<base>-spectrogram.png -> <base>-spectrogram-<what>.jpg"""
  return (out_file[:-4] if out_file.lower().endswith(('.png', '.jpg')) else out_file) + '-' + what + '.jpg'


def nice_step(span, want):
  """A round tick step (1, 2 or 5 x 10^n) giving about `want` ticks over span."""
  raw = span / max(want, 1)
  p = 10 ** np.floor(np.log10(raw))
  for m in (1, 2, 5, 10):
    if m * p >= raw:
      return m * p
  return 10 * p


def full_waterfall(data, x_vals, x_label, x_fmt, times, out_file, title, colour, marks=(), xscale=1):
  """The waterfall at full resolution: one pixel per frequency point (xscale pixels with
  xscale > 1), one pixel row per spectrum row, newest at the bottom; frequency ticks on top,
  local times on the left, a title line. Written with Pillow (fast at 8192 points wide).
  data: rows x points in dB (NaN = no data, drawn as the background). marks: (x value, label)."""
  from PIL import Image, ImageDraw, ImageFont
  data = np.asarray(data, dtype=np.float32)
  ok = np.isfinite(data)
  lo, hi = (np.percentile(data[ok], 5), np.percentile(data[ok], 99.8)) if ok.any() else (0, 1)
  idx = np.clip((np.nan_to_num(data, nan=lo) - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)
  rgb = colour_lut()[idx]
  rgb[~ok] = (7, 16, 28)
  if xscale > 1:
    rgb = np.repeat(rgb, xscale, axis=1)
  h, w = rgb.shape[:2]
  try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 15)
    bold = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 22)
  except OSError:
    font = bold = ImageFont.load_default()
  left, top, pad = 70, 110, 14
  img = Image.new('RGB', (w + left + pad, h + top + pad), BG)
  img.paste(Image.fromarray(rgb), (left, top))
  dr = ImageDraw.Draw(img)
  dr.text((left, 10), title, fill=colour, font=bold)
  dr.text((left, 40), x_label, fill=DIM, font=font)
  # frequency ticks
  x0, x1 = float(x_vals[0]), float(x_vals[-1])
  step = nice_step(x1 - x0, max(4, w // 180))
  v = np.ceil(x0 / step) * step
  while v <= x1:
    px = left + (v - x0) / (x1 - x0) * (w - 1)
    dr.line([(px, top - 8), (px, top - 1)], fill=DIM, width=1)
    lab = x_fmt(v)
    tw = dr.textlength(lab, font=font)
    dr.text((px - tw / 2, top - 28), lab, fill=TEXT, font=font)
    v += step
  ends = [0, 0]                       # two label rows: a label that would overlap goes on the other
  for xv, lab in sorted(marks):
    if x0 <= xv <= x1:
      px = left + (xv - x0) / (x1 - x0) * (w - 1)
      for y in range(top, top + h, 12):
        dr.line([(px, y), (px, min(y + 5, top + h))], fill=FAINT, width=1)
      if lab:
        tw = dr.textlength(lab, font=font)
        lx = min(px + 4, left + w - tw)
        row = 0 if lx >= ends[0] + 6 else (1 if lx >= ends[1] + 6 else 0)
        dr.text((lx, top - 50 - 20 * row), lab, fill=colour, font=font)
        ends[row] = lx + tw
  # time ticks: every minute (every 2 or 5 on long images)
  if len(times) > 1:
    t0, t1 = float(times[0]), float(times[-1])
    per = max(1, int(nice_step((t1 - t0) / 60, max(3, h // 120))))
    m = (int(t0 // 60) + 1) * 60
    while m <= t1:
      if (m // 60) % per == 0:
        py = top + (m - t0) / (t1 - t0) * (h - 1)
        dr.line([(left - 8, py), (left - 1, py)], fill=DIM, width=1)
        lab = datetime.datetime.fromtimestamp(m).astimezone().strftime('%H:%M')
        dr.text((6, py - 9), lab, fill=TEXT, font=font)
      m += 60
  img.save(out_file, quality=88, optimize=True)
  return img.size


def poll(url):
  with urllib.request.urlopen(url, timeout=2) as r:
    return json.loads(r.read().decode('utf-8', 'replace'))


def record(port, samplerate, timeout_s, out_file, freq_mhz=137.1):
  url = 'http://127.0.0.1:{}/api'.format(port)
  t_rows, rows, snr, freq, ber, vlock, dlock = [], [], [], [], [], [], []
  started = time.time()
  seen = False
  fails = 0
  frozen = 0
  while time.time() - started < timeout_s + 120:
    try:
      d = poll(url)
      fails = 0
    except Exception:
      fails += 1
      if (seen and fails >= 5) or (not seen and time.time() - started > 90):
        break
      time.sleep(1)
      continue
    v = d.get('fft_values')
    if v and rows and np.array_equal(np.asarray(v, dtype=np.float32), rows[-1]):
      # the same spectrum again: SatDump stopped receiving (the pass is over and it is making
      # the products, its web server still answering with the last values). Not a new row.
      frozen += 1
      if frozen >= 20:
        break
      time.sleep(POLL_S)
      continue
    if v:
      seen = True
      frozen = 0
      demod = d.get('psk_demod', {})
      dec = d.get('ccsds_conv_concat_decoder', {})
      t_rows.append(time.time())
      rows.append(np.asarray(v, dtype=np.float32))
      snr.append(float(demod.get('snr', np.nan)))
      freq.append(float(demod.get('freq', np.nan)))
      ber.append(float(dec.get('viterbi_ber', np.nan)))
      vlock.append(1 if dec.get('viterbi_lock') in (1, True, '1') else 0)
      dlock.append(1 if dec.get('deframer_lock') in (1, True, 'true') else 0)
    if d.get('timeout_left') is not None and float(d['timeout_left']) <= 0:
      break
    time.sleep(POLL_S)

  if not rows:
    print('No spectrum received from SatDump on port {}'.format(port))
    sys.exit(1)
  n = min(len(r) for r in rows)
  np.savez_compressed(out_file, t=np.array(t_rows), fft=np.stack([r[:n] for r in rows]),
                      snr=np.array(snr), freq=np.array(freq), ber=np.array(ber),
                      vlock=np.array(vlock), dlock=np.array(dlock), samplerate=float(samplerate),
                      frequency_mhz=float(freq_mhz))
  print('Recorded {} spectra of {} bins'.format(len(rows), n))


def elevation(tle_file, sat_name, lat, lon, times):
  try:
    import ephem
    lines = [l.strip() for l in open(tle_file) if l.strip()]
    i = lines.index(sat_name)
    sat = ephem.readtle(lines[i], lines[i + 1], lines[i + 2])
    gs = ephem.Observer()
    gs.lat, gs.lon, gs.elevation = str(lat), str(lon), 0
    out = []
    for t in times:
      gs.date = ephem.Date(datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(tzinfo=None))
      sat.compute(gs)
      out.append(np.degrees(float(sat.alt)))
    return np.array(out)
  except Exception:
    return None


def runs(mask):
  '''(start, end) index pairs where mask is true'''
  out, start = [], None
  for i, m in enumerate(list(mask) + [False]):
    if m and start is None:
      start = i
    elif not m and start is not None:
      out.append((start, i - 1))
      start = None
  return out


def render(data_file, out_file, sat_name, tle_file, lat, lon, min_elev):
  import matplotlib
  matplotlib.use('Agg')
  import matplotlib.pyplot as plt
  import matplotlib.dates as mdates
  from matplotlib.colors import LinearSegmentedColormap
  from matplotlib.patches import FancyBboxPatch

  plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'text.color': TEXT,
                       'axes.labelcolor': DIM, 'xtick.color': DIM, 'ytick.color': DIM})
  d = np.load(data_file)
  t, fft, snr, dlock, vlock = d['t'], d['fft'], d['snr'], d['dlock'], d['vlock']
  # spectra repeated at the end (SatDump done receiving, still answering) are not signal
  n = len(fft)
  while n > 1 and np.array_equal(fft[n - 1], fft[n - 2]):
    n -= 1
  pll = d['freq'] if 'freq' in d.files else np.full(len(t), np.nan)
  t, fft, snr, dlock, vlock, pll = t[:n], fft[:n], snr[:n], dlock[:n], vlock[:n], pll[:n]
  # the first spectra after SatDump starts are not settled yet (far too strong): drop them
  med = np.median(fft, axis=1)
  good = med < np.median(med) + 6
  first = int(np.argmax(good)) if good.any() else 0
  t, fft, snr, dlock, vlock, pll = t[first:], fft[first:], snr[first:], dlock[first:], vlock[first:], pll[first:]
  fs = float(d['samplerate'])
  fmhz = float(d['frequency_mhz']) if 'frequency_mhz' in d.files else 137.1
  nbin = fft.shape[1]
  colour = SAT_COLOURS.get(sat_name, '#f472b6')

  # frequency of each bin (the FFT is centred on the tuned frequency); keep +/- SPAN_HZ
  f_khz = (np.arange(nbin) - nbin / 2) * fs / nbin / 1e3
  keep = np.abs(f_khz) <= SPAN_HZ / 1e3
  wf = fft[:, keep]
  f_khz = f_khz[keep]
  lo, hi = np.percentile(wf, 5), np.percentile(wf, 99.7)

  local = [datetime.datetime.fromtimestamp(x).astimezone() for x in t]
  start, end = local[0], local[-1]
  tz = start.tzinfo

  # the full-resolution waterfall next to the card (<base>-spectrogram-full.jpg)
  try:
    full_waterfall(wf, f_khz, 'Offset from {:.4f} MHz (kHz)  ·  {:.0f} Hz a point  ·  a row every {:.1f} s'.format(
                   fmhz, fs / nbin, float(np.median(np.diff(t))) if len(t) > 1 else 1), lambda v: '{:+g}'.format(v),
                   t, full_name(out_file, 'full'), '{}  ·  {}'.format(sat_name, start.strftime('%d/%m/%Y %H:%M')),
                   colour, marks=[(0, '')], xscale=max(1, 1200 // len(f_khz)))
  except Exception as e:
    print('Full-resolution spectrogram not written: %s' % e)

  png = out_file.lower().endswith('.png')
  fig = plt.figure(figsize=(6.4, 9.0), dpi=160)
  if png:
    fig.patch.set_alpha(0)
    fig.patches.append(FancyBboxPatch((0.004, 0.003), 0.992, 0.994, transform=fig.transFigure,
                                      boxstyle='round,pad=0,rounding_size=0.02',
                                      facecolor=BG, edgecolor='#22344d', linewidth=1.2, zorder=-10))
  else:
    fig.patch.set_facecolor(BG)

  # minutes in which the satellite itself sent a bare carrier (a fault of its transmitter)
  dop = doppler(tle_file, sat_name, lat, lon, t, fmhz * 1e6)
  bare = satellite_carrier(fft, fs, dop)
  shown_snr = np.where(bare, np.nan, snr) if 0 < bare.mean() < 0.5 else snr     # a carrier's "SNR" is no LRPT SNR
  row_s = float(np.median(np.diff(t))) if len(t) > 1 else 1.0                  # a row is about half a second
  locked = int(round(dlock.sum() * row_s))
  fig.text(0.06, 0.972, sat_name, fontsize=15, fontweight='bold', color=colour, va='top')
  fig.text(0.94, 0.972, 'Spectrogram', fontsize=10, color=DIM, va='top', ha='right')
  fig.text(0.06, 0.937, '{}  ·  {}–{}  ·  {:.1f} MHz'.format(start.strftime('%a %d/%m/%Y'),
           start.strftime('%H:%M'), end.strftime('%H:%M %Z'), fmhz), fontsize=10, color=TEXT, va='top')
  fig.text(0.06, 0.910, 'peak SNR {:.1f} dB  ·  decoder locked {:d} min {:02d} s'.format(
           np.nanmax(shown_snr) if len(snr) else 0, locked // 60, locked % 60), fontsize=9.5, color=DIM, va='top')

  # waterfall
  ax = fig.add_axes([0.13, 0.36, 0.80, 0.52])
  ax.set_facecolor(PANEL)
  cmap = LinearSegmentedColormap.from_list('sw1', ['#07101c', '#14284a', '#1f5a8a', '#2fa0a0',
                                                   '#f2d06b', '#fff6d8'])
  tnum = mdates.date2num(local)
  ax.imshow(pool_cols(wf, 800), aspect='auto', cmap=cmap, vmin=lo, vmax=hi, interpolation='antialiased',
            extent=[f_khz[0], f_khz[-1], tnum[-1], tnum[0]])
  ax.yaxis_date(tz)
  ax.yaxis.set_major_formatter(mdates.DateFormatter('%H:%M', tz=tz))
  ax.set_xlabel('Offset from {:.1f} MHz (kHz)'.format(fmhz))
  for s in ax.spines.values():
    s.set_color('#2a3a50')
  ax.axvline(0, color=FAINT, linewidth=0.6, linestyle=(0, (3, 4)))

  # SNR with the lock periods, and the satellite elevation
  bx = fig.add_axes([0.13, 0.065, 0.80, 0.175])
  bx.set_facecolor(PANEL)
  for s in bx.spines.values():
    s.set_color('#2a3a50')
  bx.grid(color=GRID, linewidth=0.7)
  for a, b in runs(dlock > 0):
    bx.axvspan(local[a], local[b], color=LOCK, alpha=0.12, linewidth=0)
  bx.plot(local, snr, color=colour, linewidth=1.6)
  bx.set_ylabel('SNR (dB)')
  bx.set_ylim(0, max(10, np.nanmax(snr) * 1.15 if len(snr) else 10))
  bx.set_xlim(local[0], local[-1])
  bx.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M', tz=tz))
  el = elevation(tle_file, sat_name, lat, lon, t)
  write_stats(data_file, t, shown_snr, dlock, el, min_elev,
              freq_offset(tle_file, sat_name, lat, lon, t, pll, dlock, fmhz),
              sky_track(tle_file, sat_name, lat, lon, t, snr, dlock),
              find_spurs(fft, fs, fmhz), int(round(bare.sum() * row_s)))
  if el is not None:
    ex = bx.twinx()
    ex.plot(local, el, color='#9fd3ff', linewidth=1, linestyle=(0, (2, 2)), alpha=0.8)
    ex.axhline(min_elev, color=FAINT, linewidth=0.6, linestyle=(0, (3, 4)))
    ex.set_ylim(0, 90)
    ex.set_yticks([0, 30, 60, 90])
    ex.set_ylabel('Elevation (°)', color=DIM)
    for s in ex.spines.values():
      s.set_visible(False)
  fig.text(0.13, 0.268, '■', color=LOCK, alpha=0.5, fontsize=9, va='center')
  fig.text(0.155, 0.268, 'decoder locked   ', color=DIM, fontsize=8.5, va='center')
  fig.text(0.40, 0.268, '—', color=colour, fontsize=10, va='center', fontweight='bold')
  fig.text(0.43, 0.268, 'SNR   ', color=DIM, fontsize=8.5, va='center')
  if el is not None:
    fig.text(0.53, 0.268, '- -', color='#9fd3ff', fontsize=9, va='center')
    fig.text(0.575, 0.268, 'elevation', color=DIM, fontsize=8.5, va='center')

  if png:
    fig.savefig(out_file, facecolor='none')
  else:
    fig.savefig(out_file, facecolor=BG)
  plt.close(fig)


def doppler(tle_file, sat_name, lat, lon, times, freq_hz):
  """Expected Doppler shift (Hz) of freq_hz for each time, from the TLE (None when unknown)."""
  try:
    import ephem
    lines = [l.strip() for l in open(tle_file) if l.strip()]
    i = lines.index(sat_name)
    sat = ephem.readtle(lines[i], lines[i + 1], lines[i + 2])
    gs = ephem.Observer()
    gs.lat, gs.lon, gs.elevation = str(lat), str(lon), 0
    out = []
    for t in times:
      gs.date = ephem.Date(datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(tzinfo=None))
      sat.compute(gs)
      out.append(-float(sat.range_velocity) / 299792458.0 * freq_hz)
    return np.array(out)
  except Exception:
    return None


def freq_offset(tle_file, sat_name, lat, lon, t, pll, dlock, fmhz):
  '''The receiver's own frequency error on this pass (v2.17.0, the PPM advisor): SatDump's carrier
  loop (psk_demod "freq", Hz from the tuned frequency) while the decoder was locked, less the
  Doppler shift expected from the TLE; the median of what is left, in Hz (None when unknown).'''
  try:
    locked = (np.asarray(dlock) > 0) & np.isfinite(pll)
    if locked.sum() < 20:
      return None
    dop = doppler(tle_file, sat_name, lat, lon, np.asarray(t)[locked], fmhz * 1e6)
    if dop is None:
      return None
    return float(np.median(np.asarray(pll)[locked] - dop))
  except Exception:
    return None


def sky_track(tle_file, sat_name, lat, lon, t, snr, dlock, step=10):
  '''Where the satellite was and how the decoder did there (v2.17.0, the horizon map): one point
  per step seconds, [azimuth, elevation, % of the time locked, peak SNR], whole numbers.'''
  try:
    import ephem
    lines = [l.strip() for l in open(tle_file) if l.strip()]
    i = lines.index(sat_name)
    sat = ephem.readtle(lines[i], lines[i + 1], lines[i + 2])
    gs = ephem.Observer()
    gs.lat, gs.lon, gs.elevation = str(lat), str(lon), 0
    t = np.asarray(t, dtype=float)
    lock = np.asarray(dlock) > 0
    snr = np.nan_to_num(np.asarray(snr, dtype=float))
    out = []
    for a in np.arange(t[0], t[-1], step):
      w = (t >= a) & (t < a + step)
      if not w.any():
        continue
      gs.date = ephem.Date(datetime.datetime.fromtimestamp(a + step / 2, datetime.timezone.utc).replace(tzinfo=None))
      sat.compute(gs)
      out.append([int(round(np.degrees(float(sat.az)))) % 360, int(round(np.degrees(float(sat.alt)))),
                  int(round(100 * lock[w].mean())), int(round(float(snr[w].max())))])
    return out or None
  except Exception:
    return None


# the LRPT signal's half width around the tuned frequency (72 ksym/s QPSK, ~120 kHz wide)
LRPT_HALF_HZ = 60e3


def find_spurs(fft, fs, fmhz, max_n=12):
  """Steady narrow lines in the pass's spectrum (v1.6.0, the interference finder): carriers made
  by the dongle, the Pi, its power supply or another dongle on the same antenna, or overload
  products. A satellite's signal is wide and slides with the Doppler shift; a spur is narrow
  (under ~3 kHz), stays on its frequency and is there for most of the pass. Returns
  [[MHz, dB above the noise around it, % of the rows present, 1 if inside the LRPT signal], …],
  strongest first. The RTL-SDR's own DC spike at the tuned frequency is left out."""
  try:
    fft = np.asarray(fft, dtype=float)
    if fft.ndim != 2 or len(fft) < 20:
      return []
    nbin = fft.shape[1]
    hz = fs / nbin
    off = (np.arange(nbin) - nbin / 2) * hz
    med = np.median(fft, axis=0)
    # the noise floor around each point: a running median over ~25 kHz
    w = max(11, int(25e3 / hz) | 1)
    pad = np.pad(med, w // 2, mode='edge')
    floor = np.array([np.median(pad[i:i + w]) for i in range(0, nbin, 1)]) if nbin <= 8192 else med
    excess = med - floor
    cand = excess >= 6.0
    cand &= np.abs(off) > max(750.0, 3 * hz)                # not the DC spike
    out = []
    i = 0
    rows_floor = None
    while i < nbin:
      if not cand[i]:
        i += 1
        continue
      j = i
      while j + 1 < nbin and cand[j + 1]:
        j += 1
      width = (j - i + 1) * hz
      if width <= 3000:
        k = i + int(np.argmax(excess[i:j + 1]))
        if rows_floor is None:
          rows_floor = np.median(fft, axis=1)
        present = float(np.mean(fft[:, k] - rows_floor >= 4.0)) * 100
        if present >= 70:
          out.append([round(float(fmhz + off[k] / 1e6), 4), round(float(excess[k]), 1), int(round(present)),
                      1 if abs(off[k]) <= LRPT_HALF_HZ else 0])
      i = j + 1
    out.sort(key=lambda r: -r[1])
    return out[:max_n]
  except Exception as e:                                  # never stop the picture for it
    print('Spurs not looked for: %s' % e)
    return []


def satellite_carrier(fft, fs, dop):
  """The rows (a mask) in which the satellite sent a bare carrier (v1.16.0): a narrow line that slides
  with its Doppler shift, in the middle of its signal. A healthy LRPT signal has none. METEOR-M2 3 did
  it on 26-28/12/2026 (ten passes, nothing decoded) and for a minute on 01/01/2027: a fault of its
  transmitter, which the SNR alone reads as a strong signal. dop: the Doppler shift per row in Hz."""
  none = np.zeros(len(fft), dtype=bool)
  try:
    fft = np.asarray(fft, dtype=np.float32)
    block = 20                                            # rows averaged together, about 10 s
    nb = len(fft) // block
    if dop is None or nb < 6 or fft.ndim != 2:
      return none
    nbin = fft.shape[1]
    hz = fs / nbin
    reach = int(18e3 / hz)                                # looked at: +/-18 kHz around the satellite
    wide = reach + int(8e3 / hz)
    mid = fft[:, nbin // 2 - wide:nbin // 2 + wide + 1]
    med = np.median(mid, axis=0)                          # steady lines (interference, the DC spike) go
    w = max(5, int(3e3 / hz)) | 1
    pad = np.pad(med, w, mode='edge')
    mid = mid - np.maximum(med - np.array([np.median(pad[i:i + 2 * w + 1]) for i in range(len(med))]), 0)
    at = np.arange(-reach, reach + 1)
    rows = np.stack([mid[r, np.clip(wide + int(round(dop[r] / hz)) + at, 0, mid.shape[1] - 1)]
                     for r in range(nb * block)]).reshape(nb, block, -1).mean(axis=1)
    near, far = max(2, int(750 / hz)), max(6, int(3e3 / hz))
    excess = np.stack([rows[:, j] - np.median(np.concatenate(
                         [rows[:, max(0, j - far):max(0, j - near)], rows[:, j + near + 1:j + far + 1]], axis=1), axis=1)
                       for j in range(near + 1, len(at) - near - 1)], axis=1)
    offs = at[near + 1:len(at) - near - 1] * hz
    excess = excess[:, np.abs(offs) <= 6000]              # the receiver's own error: one offset all pass
    j = int(np.argmax(np.clip(excess, 0, 15).mean(axis=0)))
    hit = excess[:, max(0, j - 2):j + 3].max(axis=1) >= 8
    mask = none.copy()
    for a, b in runs(hit):
      if b - a >= 2:                                      # 30 s or more
        mask[a * block:(b + 1) * block] = True
    return mask
  except Exception as e:                                  # never stop the picture for it
    print('Carrier not looked for: %s' % e)
    return none


def write_stats(data_file, t, snr, dlock, el, min_elev, offset_hz=None, sky=None, spurs=None, carrier_s=None):
  """The pass's numbers for the web panel, next to the data file (<data>.json): seconds recorded,
  seconds the decoder was locked, peak SNR, mean SNR while locked, and the quality: the share of
  the time the satellite was above the minimum elevation that the decoder was locked (0-100).
  A QFH typically keeps lock for most of a good pass above 15°; 0 means nothing was decoded."""
  import json
  try:
    n = len(t)
    if n < 2:
      return
    dt = float(np.median(np.diff(t))) or 1.0
    locked = dlock > 0
    snr = np.nan_to_num(np.asarray(snr, dtype=float))
    stats = {
      'seconds': int(round(n * dt)),
      'locked_s': int(round(locked.sum() * dt)),
      'snr_peak': round(float(snr.max()), 1),
      'snr_avg': round(float(snr[locked].mean()), 1) if locked.any() else 0.0,
    }
    if el is not None:
      up = np.asarray(el) >= float(min_elev)
      stats['quality'] = int(round(100.0 * (locked & up).sum() / up.sum())) if up.any() else None
    if stats.get('quality') is None:
      stats['quality'] = int(round(100.0 * locked.mean()))
    if offset_hz is not None:
      stats['freq_offset'] = int(round(offset_hz))
    if sky:
      stats['sky'] = sky
    if spurs is not None:
      stats['spurs'] = spurs
    if carrier_s is not None:
      stats['carrier_s'] = carrier_s
    with open(data_file[:-4] + '.json' if data_file.endswith('.npz') else data_file + '.json', 'w') as f:
      json.dump(stats, f)
  except Exception as e:                                # the picture matters more
    print('Pass statistics not written: %s' % e)


def main():
  a = sys.argv
  if len(a) in (6, 7) and a[1] == 'record':
    record(int(a[2]), float(a[3]), float(a[4]), a[5], float(a[6]) if len(a) == 7 else 137.1)
  elif len(a) == 9 and a[1] == 'render':
    render(a[2], a[3], a[4], a[5], a[6], a[7], float(a[8]))
  else:
    print(__doc__ if __doc__ else 'see the header of this file for usage')
    print('usage: spectrogram.py record <port> <samplerate_hz> <timeout_s> <data.npz> [frequency_mhz]')
    print('       spectrogram.py render <data.npz> <out.png> <sat_name> <tle_file> <lat> <lon> <min_elev>')
    sys.exit(1)


if __name__ == '__main__':
  main()
