#!/usr/bin/env python3
"""HRPT from the polar weather satellites (v1.19.0, docs/hrpt.md): the catalogue, the passes, the
signal while one is recorded, and the pictures. The full-resolution broadcast on 1.7 GHz, for a dish
that follows the satellite (docs/rotator.md).

  hrpt.py check "LIST"                  exit 1 with a message when hrpt_sats names an unknown one
  hrpt.py rotator-sats "LIST" "ROTATOR_SATS"
                                        rotator_sats as the rotator uses it with HRPT on
  hrpt.py plan NAME RECEIVER            "<ok|rate> <pipeline> <MHz> <sample rate> <SatDump source>"
  hrpt.py norads "LIST"                 NORAD=NAME of each one (backup_tle.py)
  hrpt.py tle WEATHER_TXT OUT "LIST"    their orbits under the names used here
  hrpt.py passes TLE "LIST" START END MIN_ELEV START_ELEV LAT LON ALT
                                        the passes, one a line, tab-separated: name, start, end, max
                                        elevation, azimuth at the start, azimuth at the top,
                                        direction, E or W, 1 (recorded) or 0 (a higher one overlaps)
  hrpt.py planjson NAME                 JSON for the Passes page (predict_passes.plan)
  hrpt.py watch PORT OUT STATS END KEY=VALUE…
                                        every 5 s until END (epoch): SatDump's signal into OUT (the
                                        web panel's state line), the pass's numbers into STATS
  hrpt.py pictures DIR OUT DAYLIGHT FLIP TIMES_OK
                                        SatDump's pictures of a pass as OUT/<name>.png; prints the
                                        one for the pass's card

NAME is the satellite as scheduled ("M2-4 HRPT", "METOP-B"). Checked on 01/01/2027: NOAA's HRPT
satellites were switched off in 2025, and the FengYun-3 ones send on X-band (7.8 GHz).
"""
import json
import math
import os
import re
import sys
import time
import urllib.request

# hrpt_sats name: (name as scheduled, NORAD, CelesTrak's name, SatDump pipeline, MHz, mode,
#                  lowest sample rate)
SATS = {
    'M2-4': ('M2-4 HRPT', 59051, 'METEOR-M2 4', 'meteor_hrpt', 1700.0, 'HRPT', 2.4e6),
    'M2-3': ('M2-3 HRPT', 57166, 'METEOR-M2 3', 'meteor_hrpt', 1700.0, 'HRPT', 2.4e6),
    'METOP-B': ('METOP-B', 38771, 'METOP-B', 'metop_ahrpt', 1701.3, 'AHRPT', 4e6),
    'METOP-C': ('METOP-C', 43689, 'METOP-C', 'metop_ahrpt', 1701.3, 'AHRPT', 4e6),
}
RATES = {'rtlsdr': [2.4e6], 'airspy_mini': [3e6, 6e6], 'airspy_r2': [2.5e6, 10e6], 'hackrf': [4e6, 8e6],
         'sdrplay': [6e6, 8e6], 'mirisdr': [4e6, 8e6]}
SOURCE = {'airspy_mini': 'airspy', 'airspy_r2': 'airspy'}
GAP = 30            # s the receiver needs between two passes


def split(text):
    return [w.upper() for w in (text or '').replace(',', ' ').split()]


def known(text):
    return [k for k in SATS if k in split(text)]


def by_name(name):
    return next((v for v in SATS.values() if v[0] == name), None)


def rotator_sats(hrpt, setting):
    """rotator_sats with HRPT on: empty = the HRPT satellites only; a Meteor's LRPT pass left out when
    its HRPT is recorded and on the list (the same track, which the finer one follows)."""
    mine = ['-'.join(SATS[k][0].split()) for k in known(hrpt)]
    have = split(setting)
    if not have:
        return mine
    return [w for w in have if not (w.startswith('METEOR-') and w[7:] + '-HRPT' in mine and w[7:] + '-HRPT' in have)]


def plan(name, receiver):
    s = by_name(name)
    if s is None:
        return None
    rate = next((r for r in RATES.get(receiver, []) if r >= s[6]), None)
    return {'ok': rate is not None, 'pipeline': s[3], 'mhz': s[4], 'mode': s[5], 'rate': int(rate or s[6]),
            'source': SOURCE.get(receiver, receiver)}


def read_tles(path):
    with open(path) as f:
        lines = [l.strip() for l in f if l.strip()]
    return {int(lines[i + 1][2:7]): (lines[i + 1], lines[i + 2]) for i in range(len(lines) - 2)
            if lines[i + 1].startswith('1 ') and lines[i + 2].startswith('2 ') and lines[i + 1][2:7].isdigit()}


def write_tle(src, dst, keys):
    tles = read_tles(src)
    found = [k for k in keys if SATS[k][1] in tles]
    with open(dst + '.new', 'w') as f:
        for k in found:
            f.write('%s\n%s\n%s\n' % ((SATS[k][0],) + tles[SATS[k][1]]))
    os.replace(dst + '.new', dst)
    for k in keys:
        if k not in found:
            print('no orbit for %s in %s' % (k, src), file=sys.stderr)
    return 0 if found or not keys else 1


def passes(tle, keys, start, end, min_elev, start_elev, lat, lon, alt):
    """Every pass that climbs to min_elev, from where it is start_elev up to where it is again;
    overlapping ones (one dish): the higher wins, then the earlier."""
    import datetime
    import ephem
    tles = read_tles(tle)
    obs = ephem.Observer()
    obs.lat, obs.lon, obs.elevation, obs.pressure = str(lat), str(lon), alt, 0
    found = []
    for k in keys:
        if SATS[k][1] not in tles:
            continue
        body = ephem.readtle(SATS[k][0], *tles[SATS[k][1]])

        def look(t):
            obs.date = ephem.Date(datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(tzinfo=None))
            body.compute(obs)
            return math.degrees(body.az), math.degrees(body.alt)

        def edge(a, b):                       # the second between a and b where start_elev is crossed
            up = look(a)[1] < start_elev
            while b - a > 1:
                m = (a + b) // 2
                if (look(m)[1] < start_elev) == up:
                    a = m
                else:
                    b = m
            return b if up else a

        t, was, rise = int(start), None, None
        while t < end + 1800:
            high = look(t)[1] >= start_elev
            if high and was is False:
                rise = edge(t - 30, t)
            elif not high and was and rise is not None:
                sets = edge(t - 30, t)
                top = max(((look(x)[1], x) for x in range(rise, sets + 1, 2)))
                if top[0] >= min_elev and rise <= end:
                    found.append({'name': SATS[k][0], 'start': rise, 'end': sets, 'max': top[0],
                                  'az': look(rise)[0], 'az_top': look(top[1])[0]})
                rise = None
            was = high
            t += 30
    taken = []
    for p in sorted(found, key=lambda p: (-round(p['max'], 1), p['start'])):
        p['use'] = all(p['start'] > q['end'] + GAP or q['start'] > p['end'] + GAP for q in taken)
        if p['use']:
            taken.append(p)
    return sorted(found, key=lambda p: p['start'])


def watch(port, out, stats, end, pairs):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from geo_collect import find
    info = dict(p.split('=', 1) for p in pairs)
    begun = last = time.time()
    snrs, locked, heard = [], 0.0, False
    while time.time() < end:
        row = dict(info, state='receiving', made=int(time.time()), end=int(end), lock=False, snr=None)
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/api' % port, timeout=3) as r:
                api = json.loads(r.read().decode('utf-8', 'replace'))
            snr = [float(v) for v in find(api, 'snr') if isinstance(v, (int, float))]
            lock = [v for v in find(api, 'deframer_lock')] or [v for v in find(api, 'viterbi_lock')]
            row['lock'] = any(bool(v) for v in lock)
            if snr and max(snr) > 0:
                row['snr'] = round(max(snr), 1)
            heard = True
        except Exception:                      # SatDump is still starting, or has ended
            pass
        t = time.time()
        if row['lock']:
            locked += t - last
        if row['snr'] is not None:
            snrs.append((row['snr'], row['lock']))
        last = t
        for path, data in ((out, row), (stats, {
                'heard': heard, 'locked_s': int(round(locked)), 'seconds': int(t - begun),
                'snr_peak': max(s for s, _ in snrs) if snrs else None,
                'snr_avg': (lambda v: round(sum(v) / len(v), 1))([s for s, l in snrs if l] or [s for s, _ in snrs]) if snrs else None})):
            with open(path + '.tmp', 'w') as f:
                json.dump(data, f)
            os.replace(path + '.tmp', path)
        time.sleep(5)
    return 0


def clean(name):
    name = re.sub(r'^(rgb_)?(avhrr_3|msu_mr|mhs|amsu_a|mtvza)_(rgb_)?', '', name)
    name = name.replace('µ', 'u').replace('MSU-MR_', '').replace('AVHRR_', '').replace('_False_Color', '')
    return re.sub(r'_+', '_', re.sub(r'[^A-Za-z0-9._-]', '', name.replace(' ', '_'))).strip('_')[:80] or 'image'


# what is worth keeping of a night pass: made of infrared channels only
NIGHT_OK = re.compile(r'IR|MCIR|Thermal|Night|Cloud_Top|3b45|543b|345|Sea_Surface|Split|Enhanced|Channel_?[45]', re.I)
DAY_CARD = ('Natural_Color', 'NOAA_Natural', '3a21', '221', 'MSA', 'Channel_1', 'Channel_2')
NIGHT_CARD = ('MCIR', 'Thermal', '3b45', '543b', 'Channel_4', 'Channel_5')


def pictures(src, out, daylight, flip, times_ok):
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    os.makedirs(out, exist_ok=True)
    made = []

    def save(path, name, raw=False, small=False):
        try:
            with Image.open(path) as im:
                im.load()
                if raw:                          # one 16-bit channel: stretched to what is in it
                    im = im.convert('I').point(lambda v: v * (1 / 256.0)).convert('L')
                    im = ImageOps.autocontrast(im, cutoff=0.5)
                elif im.mode != 'RGB':
                    im = im.convert('RGB')
                lo, hi = im.convert('L').resize((64, 64)).getextrema()
                if hi - lo < 4:                  # a channel the satellite didn't send
                    return
                if flip:
                    im = im.transpose(Image.ROTATE_180)
                if small:                        # the sounders' 90 dots a line
                    k = max(1, 900 // im.width)
                    im = im.resize((im.width * k, im.height * k), Image.BICUBIC)
                im.save(os.path.join(out, name + '.png'), compress_level=1)
                made.append(name)
        except Exception as e:
            print('%s: %s' % (os.path.basename(path), e), file=sys.stderr)

    for inst in ('AVHRR', 'MSU-MR'):
        d = os.path.join(src, inst)
        names = sorted(os.listdir(d)) if os.path.isdir(d) else []
        done = [f for f in names if f.endswith('_corrected.png') and (daylight or NIGHT_OK.search(f))]
        for f in done:
            mapped = f[:-4] + '_map.png'         # the same with coasts and borders
            save(os.path.join(d, mapped if times_ok and mapped in names else f), clean(f[:-4]))
        if not made:                             # SatDump gave up on its composites: the channels
            for f in names:
                m = re.match(r'(?:AVHRR|MSU-MR)-(\w+)\.png$', f)
                if m:
                    save(os.path.join(d, f), 'Channel_' + m.group(1), raw=True)
    if made:
        for inst in ('MHS', 'MTVZA'):
            d = os.path.join(src, inst)
            for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                if '_rgb_' in f and f.endswith('.png') and not re.search(r'(_map|_corrected|_projected)\.png$', f):
                    save(os.path.join(d, f), inst + '_' + clean(f[:-4]), small=True)
    for want in (DAY_CARD if daylight else NIGHT_CARD) + ('',):
        hit = [n for n in made if want in n and not n.startswith(('MHS', 'MTVZA'))]
        if hit:
            print(hit[0])
            break
    return 0 if made else 1


def main(a):
    cmd, a = (a[0] if a else ''), a[1:]
    if cmd == 'check' and len(a) == 1:
        bad = [w for w in split(a[0]) if w not in SATS]
        if bad:
            print('hrpt_sats: "%s" is not known (%s)' % (' '.join(bad), ', '.join(SATS)), file=sys.stderr)
        return 1 if bad else 0
    if cmd == 'rotator-sats' and len(a) == 2:
        print(' '.join(rotator_sats(*a)))
        return 0
    if cmd == 'plan' and len(a) == 2:
        p = plan(*a)
        if p is None:
            return 1
        print('%s %s %s %d %s' % ('ok' if p['ok'] else 'rate', p['pipeline'], p['mhz'], p['rate'], p['source']))
        return 0
    if cmd == 'norads' and len(a) == 1:
        print('\n'.join('%d=%s' % (SATS[k][1], SATS[k][2]) for k in known(a[0])))
        return 0
    if cmd == 'tle' and len(a) == 3:
        return write_tle(a[0], a[1], known(a[2]))
    if cmd == 'passes' and len(a) == 9:
        for p in passes(a[0], known(a[1]), *(int(float(x)) for x in a[2:4]), *(float(x) for x in a[4:9])):
            south = p['az'] <= 90 or p['az'] >= 270
            print('\t'.join(str(x) for x in (p['name'], p['start'], p['end'], int(round(p['max'])), int(round(p['az'])) % 360,
                                             int(round(p['az_top'])) % 360, 'Southbound' if south else 'Northbound',
                                             'E' if p['az_top'] <= 180 else 'W', int(p['use']))))
        return 0
    if cmd == 'planjson' and len(a) == 1:
        rx = os.environ.get('HRPT_RECEIVER', 'airspy_mini')
        p = plan(a[0], rx)
        if p is None:
            print('{}')
            return 0
        print(json.dumps({'down': [{'kind': 'hrpt', 'mhz': p['mhz'], 'mode': p['mode'], 'dec': 'SatDump', 'use': 'main'}],
                          'sdr': {'type': rx}, 'gain': os.environ.get('HRPT_GAIN', ''), 'bias': os.environ.get('HRPT_BIAS_TEE') == 'true',
                          'rec': 'satdump', 'rate': p['rate'] / 1e6, 'doppler': round(p['mhz'] * 7.0 / 299792.458 * 1000, 1)},
                         separators=(',', ':')))
        return 0
    if cmd == 'watch' and len(a) >= 4:
        return watch(int(a[0]), a[1], a[2], float(a[3]), a[4:])
    if cmd == 'pictures' and len(a) == 5:
        return pictures(a[0], a[1], a[2] == '1', a[3] == 'true', a[4] == '1')
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
